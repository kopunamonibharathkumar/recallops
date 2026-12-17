"""
watcher.py - the always-on agent.

It runs in the background, watches the system log, and the moment an error
appears it checks Hindsight memory and shows a POPUP on the screen with the fix.

Run it:   python watcher.py      (stop it with Ctrl+C or by closing the window)
"""

import re
import sys
import time
import tkinter as tk
from tkinter import scrolledtext

from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # emojis in Windows terminals

import memory  # noqa: E402
import monitor  # noqa: E402
import pet  # noqa: E402

CHECK_EVERY_MS = 2000


def plain(text: str) -> str:
    """Remove markdown symbols so the popup text is easy to read."""
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return re.sub(r"^-{3,}\s*$", "", text, flags=re.M).strip()


class Watcher:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()  # no main window, only popups
        self.client = memory.get_client()
        memory.ensure_bank(self.client)
        self.offset = monitor.end_of_log()  # only watch NEW lines from now on
        print(f"👀 Watching {monitor.LOG_FILE} ... (Ctrl+C to stop)")

    def check(self) -> None:
        monitor.HEARTBEAT_FILE.write_text(str(time.time()))
        try:
            lines, self.offset = monitor.read_new_lines(self.offset)
            for group in monitor.group_errors(lines):
                self.handle(group)
        except Exception as e:  # never let the watcher die
            print(f"⚠️ watcher error: {e}")
        self.root.after(CHECK_EVERY_MS, self.check)

    def handle(self, group: dict) -> None:
        detections = monitor.load_detections()
        same = monitor.is_duplicate(group, detections)
        if same:
            same["repeats"] += group["count"]
            monitor.save_detections(detections)
            print(f"   (same problem on {group['service']} again, no new popup)")
            return

        print(f"🚨 Problem on {group['service']} ({group['count']} errors). Checking memory...")
        d = monitor.diagnose(group, self.client)
        detections.append(d)
        monitor.save_detections(detections)
        print(f"   matched past incidents: {d['incidents'] or 'none'}")
        self.popup(d)

    def popup(self, d: dict) -> None:
        """Show Mindy the pet. If anything goes wrong, fall back to a plain popup."""
        try:
            pet.show_pet(self.root, d, plain(d["answer"]))
        except Exception as e:
            print(f"   (pet could not be shown: {e}; using simple popup)")
            self.popup_simple(d)

    def popup_simple(self, d: dict) -> None:
        win = tk.Toplevel(self.root)
        win.title("IncidentMind")
        win.attributes("-topmost", True)
        w, h = 560, 520
        x = win.winfo_screenwidth() - w - 30
        y = win.winfo_screenheight() - h - 80
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.configure(bg="#1e1e1e")

        tk.Label(win, text=f"🚨  Problem detected: {d['service']}", font=("Segoe UI", 14, "bold"),
                 bg="#c0392b", fg="white", anchor="w", padx=12, pady=10).pack(fill="x")

        if d["incidents"]:
            info = "🧠 Related past incidents: " + ", ".join(d["incidents"])
            color = "#2ecc71"
        else:
            info = "🧠 Nothing similar in memory: this is a new problem"
            color = "#f1c40f"
        tk.Label(win, text=info, font=("Segoe UI", 10, "bold"), bg="#1e1e1e", fg=color,
                 anchor="w", padx=12, pady=6, wraplength=w - 30, justify="left").pack(fill="x")

        box = scrolledtext.ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#2b2b2b",
                                        fg="#eeeeee", relief="flat", padx=10, pady=8)
        box.insert("1.0", plain(d["answer"]))
        box.configure(state="disabled")
        box.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        tk.Button(win, text="Got it", command=win.destroy, font=("Segoe UI", 10, "bold"),
                  bg="#3d3d3d", fg="white", relief="flat", padx=18, pady=4).pack(pady=(0, 12))
        win.bell()
        win.lift()
        win.focus_force()

    def run(self) -> None:
        self.root.after(0, self.check)
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    Watcher().run()
