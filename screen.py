"""
screen.py - ask Windows what is on screen (no screenshots).

Windows UI Automation (the same system screen readers use) tells us every
button, checkbox and text box in a window: its name, whether it's enabled or
ticked, and its exact position. Mindy uses that to point at the right place.

Privacy rules built in:
  - we never read what is typed in text boxes, and never touch password boxes
  - sensitive windows (password managers, banking, sign-in pages) are skipped
"""

import re

import uiautomation as auto

INTERACTIVE = {
    "ButtonControl": "button",
    "CheckBoxControl": "checkbox",
    "RadioButtonControl": "radio button",
    "EditControl": "text box",
    "ComboBoxControl": "dropdown",
    "HyperlinkControl": "link",
    "ListItemControl": "list item",
    "TabItemControl": "tab",
    "MenuItemControl": "menu item",
}
SENSITIVE = re.compile(
    r"password|passwort|1password|bitwarden|keepass|lastpass|bank|net ?banking|upi|"
    r"sign[ -]?in|log[ -]?in|credential|wallet|otp", re.I)
OWN_WINDOWS = re.compile(r"^(IncidentMind|Mindy)", re.I)


def foreground_window():
    """The window the user is working in (the top-level one, not a child control)."""
    ctrl = auto.GetForegroundControl()
    return ctrl.GetTopLevelControl() if ctrl else None


def find_window(title_part: str):
    for w in auto.GetRootControl().GetChildren():
        if title_part.lower() in (w.Name or "").lower():
            return w
    return None


def is_sensitive(win) -> bool:
    return bool(SENSITIVE.search(win.Name or ""))


def _toggle_state(c) -> bool | None:
    try:
        return c.GetTogglePattern().ToggleState == auto.ToggleState.On
    except Exception:
        return None


def read_window(win, max_items: int = 60) -> dict:
    """
    Return the window title, short visible texts (for context) and a numbered
    list of controls with exact screen positions.
    """
    controls, texts = [], []
    for c, _depth in auto.WalkControl(win, maxDepth=12):
        if c is win:
            continue
        try:
            r = c.BoundingRectangle
            if c.IsOffscreen or r.width() <= 2 or r.height() <= 2:
                continue
            kind = c.ControlTypeName
            name = (c.Name or "").strip()
            if kind == "TextControl":
                if name and len(texts) < 25:
                    texts.append(name[:160])
                continue
            if kind not in INTERACTIVE:
                continue
            parent = c.GetParentControl()
            if parent and parent.ControlTypeName in ("TitleBarControl", "ScrollBarControl"):
                continue  # window minimize/close buttons and scrollbar arrows are never the next step
            item = {
                "id": len(controls) + 1,
                "type": INTERACTIVE[kind],
                "name": name[:80] or "(no name)",
                "enabled": bool(c.IsEnabled),
                "rect": (r.left, r.top, r.right, r.bottom),
            }
            if kind == "EditControl" and getattr(c, "IsPassword", False):
                item["type"] = "password box"  # we never read or type passwords
            elif kind == "EditControl":
                # Only check WHETHER the box has something in it. The text itself never leaves this function.
                try:
                    item["filled"] = bool(c.GetValuePattern().Value.strip())
                except Exception:
                    pass
            state = _toggle_state(c) if kind == "CheckBoxControl" else None
            if state is not None:
                item["checked"] = state
            controls.append(item)
            if len(controls) >= max_items:
                break
        except Exception:
            continue  # a control vanished while we were looking; skip it
    return {"title": win.Name or "(untitled window)", "texts": texts, "controls": controls}


def describe(screen: dict) -> str:
    """Turn the screen info into plain text for the AI."""
    lines = [f'Window title: "{screen["title"]}"']
    if screen["texts"]:
        lines.append("Visible text: " + " | ".join(screen["texts"]))
    lines.append("Controls:")
    for c in screen["controls"]:
        state = []
        if not c["enabled"]:
            state.append("DISABLED / greyed out")
        if "checked" in c:
            state.append("ticked" if c["checked"] else "NOT ticked")
        if "filled" in c:
            state.append("already filled in" if c["filled"] else "empty")
        extra = f" [{', '.join(state)}]" if state else ""
        lines.append(f'  {c["id"]}. {c["type"]} "{c["name"]}"{extra}')
    return "\n".join(lines)


def signature(screen: dict) -> str:
    """A fingerprint of the screen, to notice when the user did something."""
    return screen["title"] + "|" + "|".join(
        f'{c["type"]}:{c["name"]}:{c["enabled"]}:{c.get("checked")}' for c in screen["controls"])
