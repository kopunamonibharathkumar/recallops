"""
app.py - the screen. Run it with:   streamlit run app.py
"""

import os
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()  # read keys from .env BEFORE importing our modules

import streamlit as st  # noqa: E402

import agent  # noqa: E402
import memory  # noqa: E402
import monitor  # noqa: E402

st.set_page_config(page_title="IncidentMind", page_icon="🚨", layout="wide")

# Example alerts for the demo. None of these are in memory word-for-word,
# but each one looks like a problem the team has solved before.
EXAMPLE_ALERTS = {
    "Payment service 500s after deploy": (
        "[PagerDuty] SEV-1 payment-service: HTTP 5xx rate 38% (threshold 2%)\n"
        "2026-12-17T02:14:07Z ERROR c.b.payment.ChargeController - "
        "HikariPool-1 - Connection is not available, request timed out after 30000ms.\n"
        "Deploy payment-service v4.19.0 finished 40 minutes ago."
    ),
    "Checkout slow, Redis errors": (
        "[Grafana] checkout-api p95 latency 4.8s (normal 300ms)\n"
        "redis.exceptions.ResponseError: OOM command not allowed when used memory > 'maxmemory'.\n"
        "Cart page timing out for users."
    ),
    "Users logged out, 401 errors": (
        "[Datadog] auth-service: 401 responses up 900% in 10 minutes\n"
        "WARN JwtValidator - JWT signature verification failed: kid 'k-2026-12' not found in JWKS\n"
        "Mobile app users being logged out."
    ),
    "Write your own...": "",
}


# ---------- helpers ----------

def keys_missing() -> list[str]:
    missing = []
    if not os.getenv("GROQ_API_KEY"):
        missing.append("GROQ_API_KEY")
    base = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai")
    if "localhost" not in base and not os.getenv("HINDSIGHT_API_KEY"):
        missing.append("HINDSIGHT_API_KEY")
    return missing


@st.cache_resource
def hindsight_client():
    client = memory.get_client()
    memory.ensure_bank(client)
    return client


def run_agent(alert: str, use_memory: bool):
    """Returns (answer_text, memories). Shows a friendly error instead of crashing."""
    memories = None
    if use_memory:
        try:
            memories = memory.find_similar(hindsight_client(), alert)
        except Exception as e:
            st.error(f"Could not reach Hindsight memory: {e}")
            memories = []
    try:
        text = agent.answer(alert, memories)
    except Exception as e:
        text = f"⚠️ The AI model could not answer right now: {e}"
    return text, memories


def show_memories(memories: list[dict] | None):
    st.markdown("#### 🧠 What the agent remembered")
    if memories is None:
        st.caption("Memory is OFF for this answer.")
        return
    if not memories:
        st.caption("No similar past incidents found in memory.")
        return
    for m in memories:
        with st.expander(f"{m['incident']}  ·  {m['date']}"):
            st.markdown(f"**Key fact:** {m['fact']}")
            st.code(m["full_text"], language=None)


# ---------- Live monitor page ----------

def live_monitor_page():
    st.subheader("🔴 Live monitor")
    st.caption(
        "The watcher runs in the background and reads the system log. The moment something breaks, "
        "it checks memory and pops up the fix on screen. Nobody has to type anything."
    )

    st.markdown("**Simulate an outage.** This writes real-looking error lines into the system log:")
    cols = st.columns(len(monitor.SCENARIOS))
    for col, name in zip(cols, monitor.SCENARIOS):
        if col.button(name, width="stretch"):
            monitor.simulate(name)
            st.toast(f"💥 '{name}' errors written to the system log")

    if st.button("Clear detections", type="tertiary"):
        monitor.save_detections([])
        st.session_state["seen_ids"] = set()

    live_feed()


@st.fragment(run_every=2)
def live_feed():
    running = monitor.watcher_running()
    if running:
        st.success("👀 Watcher is running and watching `logs/system.log`")
        monitor.write_healthy_lines(1)  # normal traffic, so the log looks alive
    else:
        st.warning("Watcher is not running. Open a second terminal and run:  `python watcher.py`")

    detections = list(reversed(monitor.load_detections()))
    seen = st.session_state.setdefault("seen_ids", None)
    if seen is None:  # first load: don't pop up old detections
        st.session_state["seen_ids"] = {d["id"] for d in detections}
    else:
        for d in detections:
            if d["id"] not in seen:
                seen.add(d["id"])
                st.toast(f"🚨 {d['service']}: fix from memory is ready", icon="🧠")

    left, right = st.columns([3, 2])
    with left:
        st.markdown("#### 🚨 Detected problems")
        if not detections:
            st.caption("All quiet. Click a 'Simulate outage' button above.")
        for i, d in enumerate(detections):
            with st.container(border=True):
                st.markdown(f"**{d['time']} · {d['service']}** · {d['error_lines']} error lines")
                if d["incidents"]:
                    st.markdown(f"🧠 **Related past incidents:** {', '.join(d['incidents'])}")
                else:
                    st.markdown("🧠 **New problem:** nothing similar in memory yet")
                if d["repeats"]:
                    st.caption(f"🔁 Happened again {d['repeats']} more times. Grouped, so no extra popups.")
                if d.get("memory_error"):
                    st.caption(f"⚠️ Memory error: {d['memory_error']}")
                with st.expander("Suggested fix", expanded=(i == 0)):
                    st.markdown(d["answer"])
    with right:
        st.markdown("#### 📜 System log (live)")
        lines, _ = monitor.read_new_lines(max(0, monitor.end_of_log() - 3000))
        st.code("\n".join(lines[-14:]) or "(empty)", language=None)


# ---------- page ----------

st.title("🚨 IncidentMind")
st.caption("The on-call assistant that remembers every incident your team has ever fixed, powered by Hindsight memory.")

missing = keys_missing()
if missing:
    st.warning(
        "Add these to your **.env** file, then restart the app: "
        + ", ".join(f"`{k}`" for k in missing)
        + "\n\nSee README.md, step 2."
    )
    st.stop()

with st.sidebar:
    page = st.radio("Page", ["🔴 Live monitor", "🔎 Analyze an alert"])
    st.divider()
    st.header("Settings")
    mode = st.radio(
        "Analyze mode",
        ["Compare: without vs with memory", "With memory", "Without memory"],
        help="Use 'Compare' in your demo to show why memory matters.",
    )
    st.divider()
    st.caption(f"Model: `{agent.MODEL}`")
    st.caption(f"Memory bank: `{memory.BANK_ID}`")

if page == "🔴 Live monitor":
    live_monitor_page()
    st.stop()

choice = st.selectbox("Pick an example alert (or write your own)", list(EXAMPLE_ALERTS))
alert = st.text_area("Alert / error message", value=EXAMPLE_ALERTS[choice], height=130)

if st.button("Analyze incident", type="primary", disabled=not alert.strip()):
    st.session_state["alert"] = alert
    with st.spinner("Thinking..."):
        if mode.startswith("Compare"):
            st.session_state["results"] = {
                "without": run_agent(alert, use_memory=False),
                "with": run_agent(alert, use_memory=True),
            }
        elif mode == "With memory":
            st.session_state["results"] = {"with": run_agent(alert, use_memory=True)}
        else:
            st.session_state["results"] = {"without": run_agent(alert, use_memory=False)}

results = st.session_state.get("results")
if results:
    st.divider()
    if "without" in results and "with" in results:
        left, right = st.columns(2)
        with left:
            st.subheader("❌ Without memory")
            st.markdown(results["without"][0])
        with right:
            st.subheader("✅ With Hindsight memory")
            st.markdown(results["with"][0])
        show_memories(results["with"][1])
    else:
        label, (text, mems) = next(iter(results.items()))
        main, side = st.columns([3, 2])
        with main:
            st.subheader("✅ With Hindsight memory" if label == "with" else "❌ Without memory")
            st.markdown(text)
        with side:
            show_memories(mems)

    # ---- the learning step: save how it was fixed ----
    st.divider()
    st.subheader("✔️ Mark as resolved, so the agent learns")
    st.caption("Save what really happened. Next time a similar alert fires, the agent will remember it.")
    with st.form("resolve", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        service = c1.text_input("Service", placeholder="payment-service")
        severity = c2.selectbox("Severity", ["SEV-1", "SEV-2", "SEV-3"])
        minutes = c3.number_input("Minutes to resolve", min_value=1, value=15)
        title = st.text_input("Short title", placeholder="DB connection pool exhausted after deploy")
        root_cause = st.text_area("Root cause", height=70)
        fix = st.text_input("Fix that was applied")
        worked = st.radio("Did that fix work?", ["Yes", "No"], horizontal=True)
        if st.form_submit_button("Save to memory"):
            if not (service.strip() and root_cause.strip() and fix.strip()):
                st.error("Please fill in service, root cause and fix.")
            else:
                now = datetime.now(timezone.utc)
                incident = {
                    "id": f"INC-{now:%Y%m%d-%H%M%S}",
                    "date": now.isoformat(),
                    "service": service.strip(),
                    "severity": severity,
                    "title": title.strip() or root_cause.strip()[:60],
                    "alert": st.session_state.get("alert", ""),
                    "root_cause": root_cause.strip(),
                    "fixes_tried": [{"action": fix.strip(), "worked": worked == "Yes"}],
                    "minutes_to_resolve": int(minutes),
                }
                try:
                    with st.spinner("Saving to Hindsight..."):
                        memory.save_incident(hindsight_client(), incident)
                    st.success(f"Saved {incident['id']}. The agent will remember this next time.")
                except Exception as e:
                    st.error(f"Could not save to memory: {e}")
