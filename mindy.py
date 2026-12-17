"""
mindy.py - one place that draws Mindy, so the popups, the screen guide and the video all match.

Mindy has a round body, arms with little hands, legs with shoes, and an antenna light.
She comes in SKINS (colours + an accessory). Pick one in your .env file:

    MINDY_SKIN=classic      # classic, mint, sunset, berry, midnight, robot

See them all side by side:

    python mindy.py
"""

import os
import tkinter as tk

# Every skin: body colours + one accessory.
SKINS = {
    "classic":  dict(label="Classic (on-call headset)", body="#5dade2", belly="#d6eaf8", limb="#3498db", shoe="#2471a3",
                     cheek="#f5b7b1", light="#f1c40f", line="#1b2631", acc="headset", acc_color="#2c3e50"),
    "mint":     dict(label="Mint (with a bow)", body="#58d68d", belly="#e9f7ef", limb="#2ecc71", shoe="#1d8348",
                     cheek="#f5b7b1", light="#f1c40f", line="#1b2631", acc="bow", acc_color="#e74c3c"),
    "sunset":   dict(label="Sunset (cap)", body="#f5a25d", belly="#fdebd0", limb="#eb984e", shoe="#a04000",
                     cheek="#f1948a", light="#5dade2", line="#1b2631", acc="cap", acc_color="#c0392b"),
    "berry":    dict(label="Berry (glasses)", body="#f1948a", belly="#fdedec", limb="#ec7063", shoe="#922b21",
                     cheek="#fadbd8", light="#f1c40f", line="#1b2631", acc="glasses", acc_color="#1b2631"),
    "midnight": dict(label="Midnight (night shift)", body="#34495e", belly="#aab7b8", limb="#2c3e50", shoe="#17202a",
                     cheek="#d98880", light="#f4d03f", line="#0b1016", acc="headset", acc_color="#f4d03f"),
    "robot":    dict(label="Robot (bolts)", body="#aeb6bf", belly="#e5e8e8", limb="#99a3a4", shoe="#566573",
                     cheek="#85c1e9", light="#e74c3c", line="#1b2631", acc="bolts", acc_color="#566573"),
}
DEFAULT_SKIN = "classic"

# Arm poses: (shoulder, hand) for the left and right arm, in design units (body radius is 48).
POSES = {
    "wave":        (((-38, 4), (-62, -34)), ((38, 6), (56, 32))),
    "idle":        (((-38, 6), (-54, 34)), ((38, 6), (54, 34))),
    "point_left":  (((-38, 2), (-74, -2)), ((38, 6), (54, 34))),
    "point_right": (((-38, 6), (-54, 34)), ((38, 2), (74, -2))),
    "cheer":       (((-38, 2), (-58, -40)), ((38, 2), (58, -40))),
}

# The SVG box that fits every pose (x from -80 to 80, y from -96 to 74).
VIEWBOX = "-80 -96 160 170"


def get_skin(name: str | None = None) -> dict:
    name = (name or os.getenv("MINDY_SKIN") or DEFAULT_SKIN).strip().lower()
    return SKINS.get(name, SKINS[DEFAULT_SKIN])


# ---------- tkinter ----------

def draw(c: tk.Canvas, x: float, y: float, s: float = 1.0, skin: str | dict | None = None,
         pose: str = "wave", tags=("pet",), name_tag: str | None = None) -> dict:
    """Draw Mindy centred at (x, y) at scale s. Returns item ids the caller can animate:
    light, eyes_open, eyes_closed, arms."""
    k = skin if isinstance(skin, dict) else get_skin(skin)
    ln = k["line"]
    P = lambda px, py: (x + px * s, y + py * s)
    w = lambda n: max(1, round(n * s))

    def oval(cx, cy, rx, ry, **kw):
        return c.create_oval(*P(cx - rx, cy - ry), *P(cx + rx, cy + ry), tags=tags, **kw)

    def limb(a, b, color, thick):
        c.create_line(*P(*a), *P(*b), fill=ln, width=w(thick + 5), capstyle="round", tags=tags)
        return c.create_line(*P(*a), *P(*b), fill=color, width=w(thick), capstyle="round", tags=tags)

    h = {}
    # antenna
    c.create_line(*P(0, -46), *P(0, -74), fill=ln, width=w(3), tags=tags)
    h["light"] = oval(0, -81, 8, 8, fill=k["light"], outline=ln, width=w(2))
    # legs and shoes (behind the body)
    limb((-18, 28), (-20, 58), k["limb"], 11)
    limb((18, 28), (20, 58), k["limb"], 11)
    oval(-23, 62, 15, 9, fill=k["shoe"], outline=ln, width=w(2))
    oval(23, 62, 15, 9, fill=k["shoe"], outline=ln, width=w(2))
    # body and belly
    oval(0, -6, 48, 48, fill=k["body"], outline=ln, width=w(3))
    oval(0, 14, 28, 22, fill=k["belly"], outline="")
    # face
    h["eyes_open"] = [
        oval(-15, -20, 10, 10, fill="white", outline=ln, width=w(2)),
        oval(15, -20, 10, 10, fill="white", outline=ln, width=w(2)),
        oval(-14, -19, 5, 5, fill=ln, outline=""),
        oval(16, -19, 5, 5, fill=ln, outline=""),
    ]
    h["eyes_closed"] = [
        c.create_line(*P(-25, -19), *P(-5, -19), fill=ln, width=w(3), state="hidden", tags=tags),
        c.create_line(*P(5, -19), *P(25, -19), fill=ln, width=w(3), state="hidden", tags=tags),
    ]
    oval(-30, -4, 6, 4, fill=k["cheek"], outline="")
    oval(30, -4, 6, 4, fill=k["cheek"], outline="")
    c.create_arc(*P(-11, -13), *P(11, 5), start=200, extent=140, style="arc", outline=ln, width=w(3), tags=tags)
    _accessory_tk(c, k, P, w, oval, tags)
    # arms with hands (in front of the body)
    h["arms"] = []
    for shoulder, hand in POSES.get(pose, POSES["wave"]):
        h["arms"].append(limb(shoulder, hand, k["limb"], 10))
        h["arms"].append(oval(hand[0], hand[1], 8, 8, fill=k["body"], outline=ln, width=w(2)))
    if name_tag:
        x1, y1 = P(-30, 76)
        x2, y2 = P(30, 94)
        c.create_rectangle(x1, y1, x2, y2, fill="white", outline=ln, width=w(2), tags=tags)
        c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=name_tag, font=("Segoe UI", max(7, round(8 * s)), "bold"),
                      fill=ln, tags=tags)
    return h


def _accessory_tk(c, k, P, w, oval, tags):
    a, col, ln = k["acc"], k["acc_color"], k["line"]
    if a == "headset":
        c.create_arc(*P(-50, -58), *P(50, 42), start=15, extent=150, style="arc", outline=col, width=w(6), tags=tags)
        for sx in (-1, 1):
            c.create_rectangle(*P(sx * 52 - 7, -20), *P(sx * 52 + 7, 4), fill=col, outline=ln, width=w(2), tags=tags)
        c.create_line(*P(-50, 0), *P(-38, 14), *P(-20, 16), fill=col, width=w(3), smooth=True, tags=tags)
        oval(-18, 16, 4, 4, fill=col, outline=ln, width=w(1))
    elif a == "cap":
        c.create_arc(*P(-44, -62), *P(44, -2), start=0, extent=180, style="chord", fill=col, outline=ln, width=w(2), tags=tags)
        c.create_polygon(*P(-4, -35), *P(60, -35), *P(56, -29), *P(-4, -29), fill=col, outline=ln, width=w(2), tags=tags)
    elif a == "bow":
        c.create_polygon(*P(-36, -44), *P(-56, -58), *P(-54, -30), fill=col, outline=ln, width=w(2), tags=tags)
        c.create_polygon(*P(-36, -44), *P(-16, -60), *P(-18, -32), fill=col, outline=ln, width=w(2), tags=tags)
        oval(-36, -44, 5, 5, fill=col, outline=ln, width=w(2))
    elif a == "glasses":
        for ex in (-15, 15):
            oval(ex, -20, 14, 13, fill="", outline=col, width=w(3))
        c.create_line(*P(-2, -21), *P(2, -21), fill=col, width=w(3), tags=tags)
    elif a == "bolts":
        for sx in (-1, 1):
            oval(sx * 48, -6, 6, 6, fill=col, outline=ln, width=w(2))
        c.create_line(*P(-20, 30), *P(20, 30), fill=col, width=w(2), dash=(3, 3), tags=tags)


# ---------- SVG (for the video and the README) ----------

def svg(skin: str | dict | None = None, pose: str = "wave", extra_class: str = "") -> str:
    """Mindy as an inline SVG. The <g class="eyes"> group can be squashed to blink."""
    k = skin if isinstance(skin, dict) else get_skin(skin)
    ln = k["line"]
    cls = f"mindy {extra_class}".strip()
    out = [f'<svg viewBox="{VIEWBOX}" class="{cls}">']

    def limb(a, b, color, thick):
        out.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{ln}" stroke-width="{thick + 5}" stroke-linecap="round"/>')
        out.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{color}" stroke-width="{thick}" stroke-linecap="round"/>')

    out.append(f'<line x1="0" y1="-46" x2="0" y2="-74" stroke="{ln}" stroke-width="3"/>')
    out.append(f'<circle class="light" cx="0" cy="-81" r="8" fill="{k["light"]}" stroke="{ln}" stroke-width="2"/>')
    out.append('<g class="legs">')
    limb((-18, 28), (-20, 58), k["limb"], 11)
    limb((18, 28), (20, 58), k["limb"], 11)
    out.append(f'<ellipse cx="-23" cy="62" rx="15" ry="9" fill="{k["shoe"]}" stroke="{ln}" stroke-width="2"/>')
    out.append(f'<ellipse cx="23" cy="62" rx="15" ry="9" fill="{k["shoe"]}" stroke="{ln}" stroke-width="2"/></g>')
    out.append(f'<circle cx="0" cy="-6" r="48" fill="{k["body"]}" stroke="{ln}" stroke-width="3"/>')
    out.append(f'<ellipse cx="0" cy="14" rx="28" ry="22" fill="{k["belly"]}"/>')
    out.append(f'<g class="eyes"><circle cx="-15" cy="-20" r="10" fill="#fff" stroke="{ln}" stroke-width="2"/>'
               f'<circle cx="15" cy="-20" r="10" fill="#fff" stroke="{ln}" stroke-width="2"/>'
               f'<circle class="pupil" cx="-14" cy="-19" r="5" fill="{ln}"/><circle class="pupil" cx="16" cy="-19" r="5" fill="{ln}"/></g>')
    out.append(f'<ellipse cx="-30" cy="-4" rx="6" ry="4" fill="{k["cheek"]}"/><ellipse cx="30" cy="-4" rx="6" ry="4" fill="{k["cheek"]}"/>')
    out.append(f'<path d="M -10 -4 Q 0 7 10 -4" fill="none" stroke="{ln}" stroke-width="3" stroke-linecap="round"/>')
    out.append(_accessory_svg(k))
    out.append('<g class="arms">')
    for i, (shoulder, hand) in enumerate(POSES.get(pose, POSES["wave"])):
        out.append(f'<g class="arm arm{i}">')
        limb(shoulder, hand, k["limb"], 10)
        out.append(f'<circle cx="{hand[0]}" cy="{hand[1]}" r="8" fill="{k["body"]}" stroke="{ln}" stroke-width="2"/></g>')
    out.append('</g></svg>')
    return "".join(out)


def _accessory_svg(k) -> str:
    a, col, ln = k["acc"], k["acc_color"], k["line"]
    if a == "headset":
        return (f'<path d="M -48 -12 A 50 50 0 0 1 48 -12" fill="none" stroke="{col}" stroke-width="6"/>'
                f'<rect x="-59" y="-20" width="14" height="24" rx="3" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<rect x="45" y="-20" width="14" height="24" rx="3" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<path d="M -50 0 Q -40 16 -20 16" fill="none" stroke="{col}" stroke-width="3"/>'
                f'<circle cx="-18" cy="16" r="4" fill="{col}" stroke="{ln}" stroke-width="1"/>')
    if a == "cap":
        return (f'<path d="M -44 -32 A 44 30 0 0 1 44 -32 Z" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<path d="M -4 -35 L 60 -35 L 56 -29 L -4 -29 Z" fill="{col}" stroke="{ln}" stroke-width="2"/>')
    if a == "bow":
        return (f'<path d="M -36 -44 L -56 -58 L -54 -30 Z" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<path d="M -36 -44 L -16 -60 L -18 -32 Z" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<circle cx="-36" cy="-44" r="5" fill="{col}" stroke="{ln}" stroke-width="2"/>')
    if a == "glasses":
        return (f'<ellipse cx="-15" cy="-20" rx="14" ry="13" fill="none" stroke="{col}" stroke-width="3"/>'
                f'<ellipse cx="15" cy="-20" rx="14" ry="13" fill="none" stroke="{col}" stroke-width="3"/>'
                f'<line x1="-2" y1="-21" x2="2" y2="-21" stroke="{col}" stroke-width="3"/>')
    if a == "bolts":
        return (f'<circle cx="-48" cy="-6" r="6" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<circle cx="48" cy="-6" r="6" fill="{col}" stroke="{ln}" stroke-width="2"/>'
                f'<line x1="-20" y1="30" x2="20" y2="30" stroke="{col}" stroke-width="2" stroke-dasharray="3 3"/>')
    return ""


# ---------- gallery: python mindy.py ----------

def gallery() -> None:
    root = tk.Tk()
    root.title("Mindy skins")
    cell_w, cell_h = 220, 260
    c = tk.Canvas(root, width=cell_w * 3, height=cell_h * 2 + 40, bg="#eef5fb", highlightthickness=0)
    c.pack()
    c.create_text(cell_w * 1.5, 22, text="Pick one, then put  MINDY_SKIN=<name>  in your .env file",
                  font=("Segoe UI", 11, "bold"), fill="#12263a")
    for i, (name, k) in enumerate(SKINS.items()):
        cx, cy = (i % 3) * cell_w + cell_w // 2, 40 + (i // 3) * cell_h + 120
        draw(c, cx, cy, 1.2, k, pose="wave", tags=(name,))
        c.create_text(cx, cy + 110, text=f"{name}\n{k['label']}", font=("Segoe UI", 10, "bold"),
                      fill="#12263a", justify="center")
    root.mainloop()


if __name__ == "__main__":
    gallery()
