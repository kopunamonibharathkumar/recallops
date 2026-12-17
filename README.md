# 🚨 IncidentMind

**The on-call assistant that remembers every incident your team has ever fixed.**

🎬 **[Watch the 90-second explainer video](IncidentMind-explainer.mp4)**

When production breaks at 2am, engineers waste time re-discovering fixes the team
already found weeks ago, and repeat fixes that already failed. IncidentMind uses
[Hindsight](https://github.com/vectorize-io/hindsight) memory to remember every
past incident: the root cause, **which fixes worked, which fixes failed**, and how
long it took. When a new alert fires, it recalls similar incidents and tells you
exactly what to do (and what not to do).

**It's always on.** A background watcher reads the system logs. The moment errors
appear, it checks memory and **Mindy, a little on-call buddy, slides onto your screen**
and tells you the fix in a speech bubble, with nobody typing anything.
100 identical errors become one popup, not 100.

## The problem

- Incident knowledge lives in old Slack threads and post-mortems nobody re-reads.
- New on-call engineers repeat the same failed fixes (for example, "restart the pods").
- Every minute of downtime costs money.

## Before vs after memory (example)

| Without memory | With Hindsight memory |
|---|---|
| "Check the logs, try restarting the service, check the database..." | "This matches **INC-1031, INC-1058 and INC-1076**. Restarting did NOT work any of those times. Roll back the deploy: it fixed INC-1076 in 9 minutes. Note: all 3 happened after a Friday deploy." |

The app has a **Compare** mode that shows both answers side by side.

## How Hindsight memory is used

| Step | Hindsight call | Where in code |
|---|---|---|
| Create a memory bank with a mission ("remember incidents, which fixes worked and failed") | `create_bank` | `memory.py` → `ensure_bank()` |
| Store 25 past incidents (post-mortems) | `retain` | `memory.py` → `save_incident()`, run by `seed.py` |
| A new alert fires → search for similar past incidents | `recall` (with `include_chunks=True`) | `memory.py` → `find_similar()` |
| Errors appear in the logs → automatic recall + popup | `recall` | `watcher.py` + `monitor.py` |
| Engineer marks the incident resolved → agent learns it | `retain` | `memory.py` → `save_incident()`, the "Mark as resolved" form in `app.py` |

Every incident is stored with its date (`timestamp`), the service as a `tag`, and the
incident ID as `document_id`. So the agent can say *which* past incident matched and *when*.

**It gets better over time:** every incident you mark as resolved becomes memory. The next
similar alert is answered with that knowledge.

## How it works

```
System log ──► watcher.py spots errors, groups duplicates
                    │
                    ▼
New alert ──► Hindsight recall: "similar past incidents?"
                    │
                    ▼
        AI model (Groq) gets: alert + past incidents
                    │
                    ▼
   Answer: likely cause, fix that worked before, what NOT to do
   (shown as a desktop popup + on the Live monitor page)
                    │
                    ▼
   Engineer marks it resolved ──► Hindsight retain (agent learns)
```

## Files

| File | What it does |
|---|---|
| `app.py` | The screen (Streamlit): Live monitor page + Analyze an alert page |
| `watcher.py` | The always-on agent: watches the log, shows desktop popups |
| `guide.py` | The screen guide: Ctrl+Alt+H, Mindy points at the button to click, step by step |
| `screen.py` | Reads a window's buttons and positions from Windows UI Automation (with privacy rules) |
| `demo_installer.ps1` | A fake "CloudSync" installer for practising and demos (installs nothing) |
| `mindy.py` | Draws Mindy (arms, legs, 6 skins) for the popup and the screen guide. Run `python mindy.py` to see every skin |
| `pet.py` | Mindy, the animated pet that delivers the fix (slides in, blinks, can be dragged). Falls back to a plain popup if anything fails |
| `monitor.py` | Log reading, error grouping (no duplicate popups), outage simulator |
| `agent.py` | Sends the alert + memories to the AI model on Groq |
| `memory.py` | All Hindsight calls (create bank, retain, recall) |
| `seed.py` | Loads the past incidents into memory |
| `incidents.json` | 25 realistic past incidents for a fictional e-commerce company, "BazaarHub" |

## Run it (Windows PowerShell)

**1. Install** (in this folder):

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

**2. Add your keys.** Copy `.env.example` to `.env` and fill in:
- `GROQ_API_KEY`: free at https://console.groq.com/keys
- `HINDSIGHT_API_KEY`: from Hindsight Cloud (https://ui.hindsight.vectorize.io). Add promo code `MEMHACK1218` in Billing for $50 of credits.
- `HINDSIGHT_BASE_URL`: the API URL shown in your Hindsight Cloud dashboard (default `https://api.hindsight.ai`)

```powershell
copy .env.example .env
notepad .env
```

**3. Load past incidents into memory** (once):

```powershell
python seed.py
```

**4. Start the always-on watcher** (keep this terminal open):

```powershell
python watcher.py
```

**5. In a second terminal, start the app:**

```powershell
.\.venv\Scripts\activate
streamlit run app.py
```

## Lightweight install (watcher only)

For real servers you don't need the dashboard. The watcher alone gives the same
core power (memory, AI fixes, popups) at a fraction of the size:

| Install | Disk | RAM while running |
|---|---|---|
| Full (watcher + dashboard): `requirements.txt` | ~384 MB | ~210 MB |
| **Lightweight (watcher only): `requirements-watcher.txt`** | **~41 MB** | **~90 MB** |

```powershell
python -m venv .venv-lite
.\.venv-lite\Scripts\activate
pip install -r requirements-watcher.txt
python watcher.py
```

## 60-second demo script

**Part 1: always-on (the "wow" moment)**
1. Open the **🔴 Live monitor** page. Everything is calm, and the log shows normal traffic.
2. Click **💳 Payments failing**. Within seconds, **Mindy slides onto the screen** with the fix from memory: roll back, don't restart, and the Friday-deploy pattern.
3. Click it again. No new popup, it's grouped as "happened again".

**Part 2: before vs after memory**
1. "It's 2am. Payments are failing." Open **🔎 Analyze an alert** and pick **Payment service 500s after deploy**.
2. Mode **Compare**, then click **Analyze incident**.
3. Left side: generic advice. Right side: it names INC-1031, INC-1058 and INC-1076, says restarting didn't work, says rollback did, and spots the Friday-deploy pattern.
4. Open **What the agent remembered** to show the actual memories.
5. Fill in **Mark as resolved** and save, to show the agent learning live.
6. Run a similar alert again. The incident you just saved now shows up in memory: the agent learned.

## 🐾 Screen guide: Mindy points at the button to click

Stuck in an installer or a settings window? Press **Ctrl+Alt+H**. Mindy:

1. asks **Windows UI Automation** for the window's buttons, checkboxes and their exact positions (no screenshot),
2. checks **Hindsight memory** for steps that unblocked people in this window before,
3. asks a **local AI model** (Ollama, `qwen3.5:4b`) which ONE control to use next,
4. appears **right next to that control** with a glowing highlight and a tip,
5. waits until you click, then shows the next step, until the window closes ("All done! 🎉"),
6. saves each step that worked to memory, so the next person is guided faster.

**Tested:** on the included demo installer, Mindy guided all 6 steps correctly
(Next → tick "I accept the agreement" → Next → Next → Install → Finish), about 4-7 s per step on a
graphics card. Real mouse clicks pass through her highlight to the button.

**Privacy and safety built in:**
- No screenshots: only button names, states and positions from Windows.
- Text boxes are never read (only "filled or empty"), and password boxes are never touched.
- Password-manager, banking and sign-in windows are skipped.
- Mindy only points. She never clicks or types for you.
- The screen info goes only to the **local** AI. Memory stores only window titles and button names.

**Try it:**

```powershell
ollama pull qwen3.5:4b
powershell -ExecutionPolicy Bypass -File demo_installer.ps1
```
In a second terminal:
```powershell
.\.venv\Scripts\python guide.py
```
Click the installer window, then press **Ctrl+Alt+H**. Add `--cpu` to run the AI on the processor only.

**Limits:** works with apps that report their controls to Windows (most installers, Windows settings,
Office and browsers). Apps that draw their own buttons (some games or custom UIs) can't be guided yet.

## 🎨 Mindy's skins

Mindy has 6 looks: **classic** (blue, headset), **mint** (bow), **sunset** (cap), **berry** (glasses),
**midnight** (yellow headset) and **robot** (silver, bolts). See them all:

```powershell
.\.venv\Scripts\python mindy.py
```

Pick one by adding a line to your `.env` file, for example `MINDY_SKIN=robot`, then restart the watcher.

## Local model test (no graphics card)

We tested **Qwen3.5 4B** (Ollama, Q4, 3.3 GB) in processor-only mode (`python benchmark_local.py`),
with the same memories from Hindsight. Test machine: Intel i7-14700KF desktop, graphics card disabled.
A typical office laptop processor will likely be 2-3x slower.

| Alert | Time | Used memory correctly? |
|---|---|---|
| Payments failing | 29.5 s | ✅ Named INC-1076/1058, said roll back, warned not to restart |
| Checkout slow (Redis) | 18.5 s | ✅ Named INC-1039/1069, said add TTL + allkeys-lru, warned not to FLUSHALL |
| Users logged out (JWT) | 27.5 s | ✅ Named INC-1047, said refresh JWKS, warned not to roll back auth-service |

**Screen-guiding test** (fake stuck installer): the model correctly understood **what** to click
("I accept the agreement" first, then "Next"), but the **pixel positions it gave were wrong**.
That's why the screen guide (above) lets the AI pick *which* button, and Windows UI Automation
supplies the button's exact position on screen.

## Future plans

- **Screen guide for more apps:** use the vision model as a backup for apps that don't report their buttons to Windows.
- **IT helpdesk version:** watch employees' laptop errors (installs, drivers, VPN) instead of server logs.
- **Integrations:** receive alerts straight from PagerDuty / Datadog and post fixes to Slack.

## Tech

Python · Streamlit · Hindsight (memory) · Groq (`openai/gpt-oss-120b`)
