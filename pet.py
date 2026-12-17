"""
pet.py - "Mindy", the little on-call buddy.

When the watcher finds a problem, Mindy slides in from the corner of the screen
and tells you the fix in a speech bubble. Click "Got it" and she slides away.
Drawn with plain tkinter (no extra packages, no image files).
"""

import tkinter as tk

TRANSPARENT = "#ff00fe"  # this colour becomes see-through on Windows
W, H = 470, 600          # window size
BUBBLE = (10, 10, 460, 430)  # speech bubble box
PET_X, PET_Y = 370, 520      # centre of the pet

_open_pets: list["Pet"] = []


def _round_rect(c: tk.Canvas, x1, y1, x2, y2, r=24, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Pet:
    def __init__(self, root: tk.Tk, title: str, intro: str, related: str,
                 related_ok: bool, body: str) -> None:
        self.root = root
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)          # no title bar
        self.win.attributes("-topmost", True)
        self.win.configure(bg=TRANSPARENT)
        self.win.attributes("-transparentcolor", TRANSPARENT)

        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        slot = len(_open_pets)                   # several problems -> pets side by side
        self.target_x = max(0, sw - W - 20 - slot * (W - 40))
        self.y = max(0, sh - H - 50)
        self.x = sw                              # start just off the right edge
        self.win.geometry(f"{W}x{H}+{self.x}+{self.y}")
        _open_pets.append(self)

        c = self.c = tk.Canvas(self.win, width=W, height=H, bg=TRANSPARENT, highlightthickness=0)
        c.pack()
        self._draw_bubble(title, intro, related, related_ok, body)
        self._draw_pet()

        # drag the pet around with the mouse
        c.tag_bind("pet", "<ButtonPress-1>", self._drag_start)
        c.tag_bind("pet", "<B1-Motion>", self._drag_move)

        self.alive = True
        self.bob_dir = 1
        self.win.bell()
        self._slide_in()
        self._bob()
        self.root.after(2500, self._blink)
        self._flash(0)

    # ---------- drawing ----------

    def _draw_bubble(self, title, intro, related, related_ok, body):
        c = self.c
        x1, y1, x2, y2 = BUBBLE
        _round_rect(c, x1 + 4, y1 + 4, x2 + 4, y2 + 4, fill="#9aa5b1", outline="")  # shadow
        _round_rect(c, x1, y1, x2, y2, fill="white", outline="#2c3e50", width=3)
        # tail pointing down at the pet
        c.create_polygon(PET_X - 40, y2 - 2, PET_X - 5, y2 - 2, PET_X - 30, y2 + 34,
                         fill="white", outline="#2c3e50", width=3)
        c.create_line(PET_X - 38, y2 - 1, PET_X - 7, y2 - 1, fill="white", width=4)

        # Everything inside the bubble is stacked in a frame, so it never overlaps,
        # whatever the screen's text size is.
        inner_w = x2 - x1 - 36
        box = tk.Frame(c, bg="white")
        tk.Label(box, text=title, font=("Segoe UI", 12, "bold"), fg="#c0392b", bg="white",
                 anchor="w", justify="left", wraplength=inner_w).pack(fill="x")
        tk.Label(box, text=intro, font=("Segoe UI", 10, "bold"), fg="#2c3e50", bg="white",
                 anchor="w", justify="left", wraplength=inner_w).pack(fill="x", pady=(2, 0))
        tk.Label(box, text=related, font=("Segoe UI", 9, "bold"), bg="white",
                 fg="#1e8449" if related_ok else "#b9770e",
                 anchor="w", justify="left", wraplength=inner_w).pack(fill="x", pady=(2, 6))

        tk.Button(box, text="Got it  👍", command=self.close, font=("Segoe UI", 10, "bold"),
                  bg="#2e86c1", fg="white", activebackground="#1b4f72", activeforeground="white",
                  relief="flat", padx=16, pady=2, cursor="hand2").pack(side="bottom", pady=(6, 0))

        holder = tk.Frame(box, bg="white")
        text = tk.Text(holder, wrap="word", font=("Segoe UI", 9), bg="#f4f6f7", fg="#222",
                       relief="flat", padx=6, pady=4, width=10, height=4)
        scroll = tk.Scrollbar(holder, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.insert("1.0", body)
        text.configure(state="disabled")
        scroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        holder.pack(fill="both", expand=True)

        c.create_window(x1 + 18, y1 + 16, anchor="nw", window=box,
                        width=inner_w, height=y2 - y1 - 30)

    def _draw_pet(self):
        c, x, y = self.c, PET_X, PET_Y
        t = ("pet",)
        # antenna with alert light
        c.create_line(x, y - 50, x, y - 76, fill="#2c3e50", width=3, tags=t)
        self.light = c.create_oval(x - 8, y - 88, x + 8, y - 72, fill="#e74c3c", outline="#2c3e50", width=2, tags=t)
        # feet
        c.create_oval(x - 34, y + 40, x - 8, y + 56, fill="#2471a3", outline="#1b2631", width=2, tags=t)
        c.create_oval(x + 8, y + 40, x + 34, y + 56, fill="#2471a3", outline="#1b2631", width=2, tags=t)
        # body + belly
        c.create_oval(x - 52, y - 55, x + 52, y + 50, fill="#5dade2", outline="#1b2631", width=3, tags=t)
        c.create_oval(x - 30, y - 5, x + 30, y + 42, fill="#d6eaf8", outline="", tags=t)
        # arm waving towards the bubble
        c.create_oval(x - 70, y - 30, x - 46, y - 8, fill="#5dade2", outline="#1b2631", width=2, tags=t)
        # eyes (open) and closed eyes for blinking
        self.eyes_open = [
            c.create_oval(x - 26, y - 32, x - 6, y - 10, fill="white", outline="#1b2631", width=2, tags=t),
            c.create_oval(x + 6, y - 32, x + 26, y - 10, fill="white", outline="#1b2631", width=2, tags=t),
            c.create_oval(x - 20, y - 26, x - 10, y - 15, fill="#1b2631", outline="", tags=t),
            c.create_oval(x + 10, y - 26, x + 20, y - 15, fill="#1b2631", outline="", tags=t),
        ]
        self.eyes_closed = [
            c.create_line(x - 26, y - 20, x - 6, y - 20, fill="#1b2631", width=3, state="hidden", tags=t),
            c.create_line(x + 6, y - 20, x + 26, y - 20, fill="#1b2631", width=3, state="hidden", tags=t),
        ]
        # cheeks + smile
        c.create_oval(x - 38, y - 10, x - 26, y - 2, fill="#f5b7b1", outline="", tags=t)
        c.create_oval(x + 26, y - 10, x + 38, y - 2, fill="#f5b7b1", outline="", tags=t)
        c.create_arc(x - 12, y - 14, x + 12, y + 4, start=200, extent=140, style="arc",
                     outline="#1b2631", width=3, tags=t)
        # name tag (on a white badge, so the text edges look clean)
        _round_rect(c, x - 30, y + 58, x + 30, y + 78, r=10, fill="white", outline="#1b2631", width=2, tags=t)
        c.create_text(x, y + 68, text="Mindy", font=("Segoe UI", 8, "bold"), fill="#1b2631", tags=t)

    # ---------- animations ----------

    def _slide_in(self):
        if not self.alive:
            return
        if self.x > self.target_x:
            self.x = max(self.target_x, self.x - max(4, (self.x - self.target_x) // 6))
            self.win.geometry(f"+{self.x}+{self.y}")
            self.root.after(15, self._slide_in)

    def _bob(self):
        if not self.alive:
            return
        self.c.move("pet", 0, 2 * self.bob_dir)
        self.bob_dir *= -1
        self.root.after(450, self._bob)

    def _blink(self):
        if not self.alive:
            return
        for i in self.eyes_open:
            self.c.itemconfigure(i, state="hidden")
        for i in self.eyes_closed:
            self.c.itemconfigure(i, state="normal")

        def reopen():
            if not self.alive:
                return
            for i in self.eyes_open:
                self.c.itemconfigure(i, state="normal")
            for i in self.eyes_closed:
                self.c.itemconfigure(i, state="hidden")

        self.root.after(160, reopen)
        self.root.after(3200, self._blink)

    def _flash(self, n):
        if not self.alive:
            return
        self.c.itemconfigure(self.light, fill="#e74c3c" if n % 2 == 0 else "#f9e79f")
        self.root.after(400, self._flash, n + 1)

    def _drag_start(self, e):
        self.drag = (e.x_root - self.x, e.y_root - self.y)

    def _drag_move(self, e):
        self.x, self.y = e.x_root - self.drag[0], e.y_root - self.drag[1]
        self.target_x = self.x
        self.win.geometry(f"+{self.x}+{self.y}")

    def close(self):
        self.target_x = self.win.winfo_screenwidth() + 10
        self._slide_out()

    def _slide_out(self):
        if self.x < self.target_x:
            self.x += max(8, (self.target_x - self.x) // 5)
            self.win.geometry(f"+{self.x}+{self.y}")
            self.root.after(15, self._slide_out)
        else:
            self.alive = False
            if self in _open_pets:
                _open_pets.remove(self)
            self.win.destroy()


def show_pet(root: tk.Tk, d: dict, body: str) -> Pet:
    """Show Mindy for one detection `d` (from monitor.diagnose)."""
    if d["incidents"]:
        intro = "I remember this one! Here's what worked before 🧠"
        related = "Related past incidents: " + ", ".join(d["incidents"])
    else:
        intro = "Hmm, this one is new to me 🤔 Here's my best advice:"
        related = "Nothing similar in memory yet. Mark it resolved so I learn it!"
    return Pet(root, f"🚨 {d['service']} has a problem!", intro, related, bool(d["incidents"]), body)
