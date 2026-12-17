"""
guide.py - Mindy the on-screen guide.

Stuck in an installer or a settings window? Press Ctrl+Alt+H.
Mindy reads the window's buttons from Windows (no screenshot), checks her memory
of past walkthroughs, asks a LOCAL AI model what to do, then appears right next
to the button you need, with a glowing highlight. After you click, she looks
again and shows the next step, until you're done.

  python guide.py                     # wait for Ctrl+Alt+H (press again to stop)
  python guide.py --window "CloudSync"  # start guiding that window right away
  python guide.py --cpu               # run the AI on the processor only (office laptop mode)

Privacy: the screen info goes only to the local AI (Ollama). We never read text
boxes or passwords, and we skip password-manager, banking and sign-in windows.
"""

import argparse
import ctypes
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes

from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real screen pixels, to match Windows' button positions

import httpx  # noqa: E402

import screen  # noqa: E402

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
GUIDE_MODEL = os.getenv("GUIDE_MODEL", "qwen3.5:4b")
GUIDE_BANK = os.getenv("HINDSIGHT_GUIDE_BANK", "screen-guide-memory")
S = ctypes.windll.user32.GetDpiForSystem() / 96  # screen scale (1.0 = 100%)
TRANSPARENT = "#ff00fe"
ORANGE = "#ff8c1a"
MAX_STEPS = 12

SYSTEM_PROMPT = (
    "You are Mindy, a friendly on-screen guide. A user is stuck in a Windows app. "
    "You get the window's visible text and a numbered list of its controls with their state. "
    "Choose the ONE control the user should use next to move forward.\n"
    "Rules:\n"
    "- If a Next / Install / OK button is DISABLED, find what must be done first "
    "(for example an unticked checkbox that accepts an agreement).\n"
    "- Once the required checkbox is ticked, the next step is the Next / Install button.\n"
    "- Text boxes that are already filled in have good default values: move on with Next / Install.\n"
    "- Don't choose Cancel or Back unless that is clearly the only way forward.\n"
    "- Never type for the user. For a password box, tell them to type it themselves.\n"
    "- If the window says the process is complete, choose the Finish/Close button and set done to true.\n"
    "- If past experience is given, use it.\n"
    'Reply with ONLY JSON: {"id": <control number>, "tip": "<friendly instruction, max 18 words>", "done": <true or false>}'
)


# ---------- memory (Hindsight) ----------

def _memory_client():
    import memory
    client = memory.get_client()
    try:
        client.create_bank(bank_id=GUIDE_BANK, name="Screen Guide Memory",
                           mission="Remember which step unblocked users in each app window, "
                                   "so the next person stuck there is guided faster.")
    except Exception:
        pass
    return client


def recall_steps(title: str, texts: list[str]) -> list[str]:
    """Past walkthrough steps for this kind of window (empty if memory is unavailable)."""
    try:
        client = _memory_client()
        res = client.recall(bank_id=GUIDE_BANK, budget="low",
                            query=f'User stuck in window "{title}". Screen says: {" | ".join(texts[:3])}. Which step helped before?')
        client.close()
        return [r.text for r in res.results[:4]]
    except Exception as e:
        print(f"   (memory unavailable: {e})")
        return []


def remember_step(title: str, texts: list[str], ctrl: dict, tip: str) -> None:
    try:
        client = _memory_client()
        client.retain(
            bank_id=GUIDE_BANK,
            content=(f'In the "{title}" window, when the screen said "{texts[0] if texts else ""}", '
                     f'the user was stuck. The step that worked: {ctrl["type"]} "{ctrl["name"]}". Tip given: {tip}'),
            context="screen guidance step that worked",
            tags=["screen-guide"],
            retain_async=True,
        )
        client.close()
    except Exception as e:
        print(f"   (could not save to memory: {e})")


# ---------- local AI (Ollama) ----------

def ask_ai(screen_text: str, past: list[str], cpu: bool) -> dict:
    user = screen_text
    if past:
        user = "Past experience from memory:\n- " + "\n- ".join(past) + "\n\n" + user
    payload = {
        "model": GUIDE_MODEL, "stream": False, "think": False, "format": "json",
        "options": {"temperature": 0, "num_ctx": 4096},
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
    }
    if cpu:
        payload["options"]["num_gpu"] = 0
    r = httpx.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
    if r.status_code == 400 and "think" in r.text:
        payload.pop("think")
        r = httpx.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
    r.raise_for_status()
    return json.loads(r.json()["message"]["content"])


# ---------- drawing ----------

def draw_mindy(c: tk.Canvas, x: float, y: float, s: float) -> None:
    """Mindy, the same little character as the incident popups, at scale s."""
    def o(x1, y1, x2, y2, **kw):
        c.create_oval(x + x1 * s, y + y1 * s, x + x2 * s, y + y2 * s, **kw)
    c.create_line(x, y - 50 * s, x, y - 74 * s, fill="#2c3e50", width=max(2, 3 * s))
    o(-8, -88, 8, -72, fill="#f1c40f", outline="#2c3e50", width=2)
    o(-34, 40, -8, 56, fill="#2471a3", outline="#1b2631", width=2)
    o(8, 40, 34, 56, fill="#2471a3", outline="#1b2631", width=2)
    o(-52, -55, 52, 50, fill="#5dade2", outline="#1b2631", width=max(2, 3 * s))
    o(-30, -5, 30, 42, fill="#d6eaf8", outline="")
    o(-26, -32, -6, -10, fill="white", outline="#1b2631", width=2)
    o(6, -32, 26, -10, fill="white", outline="#1b2631", width=2)
    o(-20, -26, -10, -15, fill="#1b2631", outline="")
    o(10, -26, 20, -15, fill="#1b2631", outline="")
    o(-38, -10, -26, -2, fill="#f5b7b1", outline="")
    o(26, -10, 38, -2, fill="#f5b7b1", outline="")
    c.create_arc(x - 12 * s, y - 14 * s, x + 12 * s, y + 4 * s, start=200, extent=140,
                 style="arc", outline="#1b2631", width=max(2, 3 * s))


def _round_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def _overlay(root) -> tk.Toplevel:
    w = tk.Toplevel(root)
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    w.configure(bg=TRANSPARENT)
    w.attributes("-transparentcolor", TRANSPARENT)
    return w


class Highlight:
    """A glowing orange frame around the control to click. Its middle is see-through and click-through."""

    def __init__(self, root, rect):
        pad = int(8 * S)
        l, t, r, b = rect
        self.w = _overlay(root)
        width, height = r - l + 2 * pad, b - t + 2 * pad
        self.w.geometry(f"{width}x{height}+{l - pad}+{t - pad}")
        self.c = tk.Canvas(self.w, width=width, height=height, bg=TRANSPARENT, highlightthickness=0)
        self.c.pack()
        lw = max(3, int(4 * S))
        self.box = _round_rect(self.c, lw, lw, width - lw, height - lw, int(10 * S),
                               fill="", outline=ORANGE, width=lw)
        self.alive, self.n = True, 0
        self._pulse()

    def _pulse(self):
        if not self.alive:
            return
        self.n += 1
        self.c.itemconfigure(self.box, outline=ORANGE if self.n % 2 else "#ffd54f")
        self.w.after(350, self._pulse)

    def close(self):
        self.alive = False
        self.w.destroy()


class MindyGuide:
    """Mindy next to the target, with a speech bubble and an arrow pointing at it."""

    def __init__(self, root, text, rect=None, near=None, on_stop=None, step=None):
        self.root = root
        W, H = int(340 * S), int(230 * S)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        self.w = _overlay(root)
        c = tk.Canvas(self.w, width=W, height=H, bg=TRANSPARENT, highlightthickness=0)
        c.pack()

        if rect:  # sit beside the control, arrow pointing at it
            l, t, r, b = rect
            cy = (t + b) // 2
            side = "right" if r + W + 20 * S < sw else "left"
            x = int(r + 14 * S) if side == "right" else int(l - W - 14 * S)
            y = int(min(max(cy - H * 0.72, 10), sh - H - 10))
            ay = cy - y  # arrow height inside our window
            if side == "right":
                c.create_polygon(0, ay, 34 * S, ay - 18 * S, 34 * S, ay + 18 * S,
                                 fill=ORANGE, outline="#b35900", width=2)
                mx = W - 70 * S
            else:
                c.create_polygon(W, ay, W - 34 * S, ay - 18 * S, W - 34 * S, ay + 18 * S,
                                 fill=ORANGE, outline="#b35900", width=2)
                mx = 70 * S
        else:  # no target: sit near a point (e.g. the window corner)
            x, y = near if near else (sw - W - 40, sh - H - 80)
            x, y = int(min(max(x, 10), sw - W - 10)), int(min(max(y, 10), sh - H - 10))
            mx = W - 70 * S

        bx1, by1, bx2, by2 = 40 * S, 6 * S, W - 8 * S, 150 * S
        _round_rect(c, bx1, by1, bx2, by2, 18 * S, fill="white", outline="#2c3e50", width=max(2, int(2.5 * S)))
        header = "🐾 Mindy" + (f"  ·  step {step}" if step else "")
        tk.Label(c, text=header, font=("Segoe UI", 8, "bold"), fg="#2e86c1", bg="white").place(
            x=bx1 + 14 * S, y=by1 + 8 * S)
        tk.Label(c, text=text, font=("Segoe UI", 10, "bold"), fg="#1b2631", bg="white", justify="left",
                 wraplength=int(bx2 - bx1 - 28 * S)).place(x=bx1 + 14 * S, y=by1 + 30 * S)
        if on_stop:
            tk.Button(c, text="Stop", command=on_stop, font=("Segoe UI", 8), relief="flat", bg="#e5e8e8",
                      cursor="hand2").place(x=bx2 - 52 * S, y=by2 - 30 * S)
        draw_mindy(c, mx, 190 * S, 0.55 * S)
        self.w.geometry(f"{W}x{H}+{x}+{y}")

    def close(self):
        self.w.destroy()


# ---------- the guide ----------

class Guide:
    def __init__(self, cpu: bool):
        self.root = tk.Tk()
        self.root.withdraw()
        self.cpu = cpu
        self.events: queue.Queue = queue.Queue()
        self.session = 0
        self.win = None
        self.mindy = self.highlight = None
        self.root.after(100, self._poll_events)

    # --- hotkey (runs in its own thread) ---
    def start_hotkey(self):
        def loop():
            user32 = ctypes.windll.user32
            if not user32.RegisterHotKey(None, 1, 0x0002 | 0x0001 | 0x4000, ord("H")):  # Ctrl+Alt+H
                print("⚠️ Could not register Ctrl+Alt+H (another app may be using it).")
                return
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    self.events.put(("hotkey", None))
        threading.Thread(target=loop, daemon=True).start()
        print("🐾 Mindy is ready. Press Ctrl+Alt+H in any window where you're stuck (again to stop).")

    def _poll_events(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "hotkey":
                    if self.win:
                        self.stop("Okay, I'll stop guiding. Press Ctrl+Alt+H if you need me again!")
                    else:
                        self.start(screen.foreground_window())
                elif kind == "answer" and data["session"] == self.session:
                    self._show_answer(data)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    # --- helpers ---
    def _clear(self):
        for w in (self.mindy, self.highlight):
            if w:
                try:
                    w.close()
                except Exception:
                    pass
        self.mindy = self.highlight = None

    def _say(self, text, rect=None, near=None, stop_button=True, step=None):
        self._clear()
        self.mindy = MindyGuide(self.root, text, rect=rect, near=near,
                                on_stop=(lambda: self.stop()) if stop_button else None, step=step)

    def _corner(self):
        """A spot just outside the window, so Mindy never covers its buttons."""
        r = self.win.BoundingRectangle
        if r.right + 350 * S < self.root.winfo_screenwidth():
            return (r.right + int(10 * S), r.top)
        return (r.left - int(350 * S), r.top)

    def _alive(self) -> bool:
        hwnd = self.hwnd
        return bool(hwnd and ctypes.windll.user32.IsWindow(hwnd) and ctypes.windll.user32.IsWindowVisible(hwnd))

    # --- session ---
    def start(self, win):
        if win is None or screen.OWN_WINDOWS.match(win.Name or ""):
            return
        self.session += 1
        self.win, self.step_no = win, 0
        self.hwnd = win.NativeWindowHandle
        if screen.is_sensitive(win):
            self._say("This looks like a password, banking or sign-in window. "
                      "I don't look at those, to keep you safe. 🔒", near=self._corner())
            self.win = None
            self.root.after(5000, self._clear)
            return
        print(f"🐾 Guiding: {win.Name}")
        self.step()

    def stop(self, text=None):
        self.session += 1
        self.win = None
        if text:
            self._say(text, near=None, stop_button=False)
            self.root.after(3500, self._clear)
        else:
            self._clear()

    def step(self):
        if not self.win:
            return
        if not self._alive():
            return self._finished()
        self.step_no += 1
        if self.step_no > MAX_STEPS:
            return self.stop("We've done a lot of steps! Press Ctrl+Alt+H if you need more help.")
        info = screen.read_window(self.win)
        if not info["controls"]:
            self._say("Hmm, this app doesn't tell Windows about its buttons, so I can't point. 😔",
                      near=self._corner())
            self.win = None
            return
        self.info = info
        self._say("Let me look... 👀", near=self._corner(), step=self.step_no)
        session, cpu = self.session, self.cpu

        def work():
            t = time.time()
            try:
                past = recall_steps(info["title"], info["texts"])
                answer = ask_ai(screen.describe(info), past, cpu)
                data = {"session": session, "answer": answer, "past": past, "secs": time.time() - t}
            except Exception as e:
                data = {"session": session, "error": str(e)}
            self.events.put(("answer", data))

        threading.Thread(target=work, daemon=True).start()

    def _show_answer(self, data):
        if not self.win:
            return
        if "error" in data:
            print(f"   AI error: {data['error']}")
            return self._say(f"Sorry, my AI brain isn't reachable right now. Is Ollama running?",
                             near=self._corner())
        ans = data["answer"]
        ctrl = next((c for c in self.info["controls"] if c["id"] == ans.get("id")), None)
        tip = str(ans.get("tip") or "Click here to continue.")
        if data["past"]:
            tip += "\n🧠 I remember this one!"
        print(f"   step {self.step_no}: {ctrl['name'] if ctrl else '?'} ({data['secs']:.1f}s) - {tip!r}")
        if not ctrl:
            return self._say(tip, near=self._corner(), step=self.step_no)
        self.target, self.tip = ctrl, tip
        self._clear()
        self.highlight = Highlight(self.root, ctrl["rect"])
        self.mindy = MindyGuide(self.root, tip, rect=ctrl["rect"], on_stop=lambda: self.stop(), step=self.step_no)
        self.root.update_idletasks()
        print(f"   pointing at {ctrl['rect']}  | Mindy window at {self.mindy.w.winfo_geometry()}")
        self.pointed_sig = screen.signature(self.info)
        self.root.after(700, self._watch)

    def _watch(self):
        """Wait until the user does something (the screen changes), then guide the next step."""
        if not self.win:
            return
        if not self._alive():
            remember_threaded(self.info, self.target, self.tip)
            return self._finished()
        try:
            now = screen.read_window(self.win)
        except Exception:
            return self.root.after(700, self._watch)
        if screen.signature(now) != self.pointed_sig:
            remember_threaded(self.info, self.target, self.tip)
            self._clear()
            return self.root.after(500, self.step)
        self.root.after(700, self._watch)

    def _finished(self):
        print("   🎉 window closed: walkthrough finished")
        self.win = None
        self.session += 1
        self._say("All done! 🎉 Great job. I'll remember this to help the next person faster.",
                  stop_button=False)
        self.root.after(4500, self._clear)

    def run(self):
        self.root.mainloop()


def remember_threaded(info, ctrl, tip):
    threading.Thread(target=remember_step, args=(info["title"], info["texts"], ctrl, tip), daemon=True).start()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", help="start guiding the window whose title contains this text")
    ap.add_argument("--cpu", action="store_true", help="run the AI on the processor only")
    args = ap.parse_args()

    g = Guide(cpu=args.cpu)
    g.start_hotkey()
    if args.window:
        def begin():
            w = screen.find_window(args.window)
            if w:
                g.start(w)
            else:
                print(f"No window with '{args.window}' in its title.")
        g.root.after(300, begin)
    g.run()
