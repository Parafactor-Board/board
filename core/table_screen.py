"""The table screen: a monitor built into the table whose edges are partly covered by the table's frame, not
necessarily evenly. The wizard (TableScreenDialog -> Calibrator) records how much of each edge is hidden, as a
fraction of the monitor's size, in config.json "table_screen":

    {"device": "\\\\.\\DISPLAY2", "monitor": [x, y, w, h], "insets": {"left": 0.031, "top": 0.02, "right": 0.054, "bottom": 0.012}}

Plugins get it in the KERET_TABLE_SCREEN environment variable (env_value): the same plus "visible": [x, y, w, h],
the uncovered part in desktop pixels of the monitor as it is now, and "desktop_origin": the top-left corner of all
monitors together (engines like Godot count from there). Pixels are physical (the launcher is DPI aware); a plugin
that is not DPI aware should use the fractions on its own monitor rectangle instead.
"""

import ctypes
import json
import sys
import tkinter as tk
from ctypes import wintypes

import customtkinter as ctk

from i18n import _

EDGES = ("left", "top", "right", "bottom")
MAX_COVER = 0.45          # per edge, so the visible part never collapses
MIN_VISIBLE = 0.1         # of the monitor, per axis
DEFAULT_INSETS = {e: 0.05 for e in EDGES}


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def monitors():
    """-> [{"device", "x", "y", "w", "h", "primary"}], primary first, then left to right (desktop pixels)."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    found = []

    def collect(hmon, _hdc, _rect, _data):
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            found.append({"device": info.szDevice, "x": r.left, "y": r.top, "w": r.right - r.left,
                          "h": r.bottom - r.top, "primary": bool(info.dwFlags & 1)})
        return 1

    proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)(collect)
    user32.EnumDisplayMonitors(None, None, proc, 0)
    found.sort(key=lambda m: (not m["primary"], m["x"], m["y"]))
    return found


def monitor_label(index, mon):
    text = f"{index + 1}: {mon['w']}×{mon['h']}  {mon['device']}"
    return text + ("  " + _("(elsődleges)") if mon["primary"] else "")


def clamp_insets(insets):
    """Every edge 0..MAX_COVER and at least MIN_VISIBLE left visible on both axes."""
    out = {e: min(max(float((insets or {}).get(e, 0) or 0), 0.0), MAX_COVER) for e in EDGES}
    for a, b in (("left", "right"), ("top", "bottom")):
        extra = out[a] + out[b] - (1 - MIN_VISIBLE)
        if extra > 0:
            out[a] -= extra / 2
            out[b] -= extra / 2
    return out


def visible_rect(mon, insets):
    """The uncovered part of a monitor ({"x", "y", "w", "h"}) -> [x, y, w, h] in the same pixels."""
    i = clamp_insets(insets)
    left, top = round(mon["w"] * i["left"]), round(mon["h"] * i["top"])
    right, bottom = round(mon["w"] * (1 - i["right"])), round(mon["h"] * (1 - i["bottom"]))
    return [mon["x"] + left, mon["y"] + top, right - left, bottom - top]


def find_monitor(device, mons):
    return next((m for m in mons if m["device"] == device), None)


def entry(mon, insets):
    """The config.json "table_screen" value."""
    return {"device": mon["device"], "monitor": [mon["x"], mon["y"], mon["w"], mon["h"]],
            "insets": {e: round(v, 5) for e, v in clamp_insets(insets).items()}}


def env_value(saved, mons=None):
    """KERET_TABLE_SCREEN for the plugins, or None if no table screen is set. The monitor is looked up again by
    its device name (it may have moved or changed resolution); if it is not connected, the saved rectangle is used."""
    if not isinstance(saved, dict) or not saved.get("device"):
        return None
    mons = monitors() if mons is None else mons
    mon = find_monitor(saved["device"], mons)
    connected = mon is not None
    if mon is None:
        x, y, w, h = (saved.get("monitor") or [0, 0, 0, 0])[:4]
        mon = {"x": x, "y": y, "w": w, "h": h}
    insets = clamp_insets(saved.get("insets"))
    origin = [min(m["x"] for m in mons), min(m["y"] for m in mons)] if mons else [0, 0]
    return json.dumps({"device": saved["device"], "connected": connected,
                       "monitor": [mon["x"], mon["y"], mon["w"], mon["h"]],
                       "visible": visible_rect(mon, insets), "insets": insets, "desktop_origin": origin})


def describe(saved, mons):
    if not isinstance(saved, dict) or not saved.get("device"):
        return _("Nincs beállítva.")
    i = clamp_insets(saved.get("insets"))
    index = next((n for n, m in enumerate(mons) if m["device"] == saved["device"]), None)
    where = f"{index + 1}. monitor ({saved['device']})" if index is not None else \
        _("{device} (most nincs csatlakoztatva)").format(device=saved["device"])
    pct = lambda v: f"{v * 100:.1f}%"   # noqa: E731
    return _("Beállítva: {where}. Takarás: bal {l}, fent {t}, jobb {r}, lent {b}.").format(
        where=where, l=pct(i["left"]), t=pct(i["top"]), r=pct(i["right"]), b=pct(i["bottom"]))


def identify(root, mons, seconds=3):
    """A big number in the middle of every monitor, for a few seconds."""
    for n, mon in enumerate(mons):
        w = tk.Toplevel(root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        size = max(160, mon["h"] // 4)
        w.geometry(f"{size}x{size}+{mon['x'] + (mon['w'] - size) // 2}+{mon['y'] + (mon['h'] - size) // 2}")
        tk.Label(w, text=str(n + 1), bg="#1f6aa5", fg="white", font=("Segoe UI", size // 2, "bold")).pack(
            fill="both", expand=True)
        w.after(seconds * 1000, w.destroy)


class Calibrator:
    """Full screen on the table monitor: four yellow lines are dragged (mouse, touch, or keys) to where the frame's
    cover begins. Enter / "Mentés" calls on_save(insets), Esc / "Mégse" closes."""

    GRID = 100
    PICK = 60     # px: how near an edge a press picks it

    def __init__(self, root, mon, insets, on_save):
        self.mon, self.on_save = mon, on_save
        self.w, self.h = mon["w"], mon["h"]
        i = clamp_insets(insets)
        self.pos = {"left": i["left"] * self.w, "top": i["top"] * self.h,
                    "right": (1 - i["right"]) * self.w, "bottom": (1 - i["bottom"]) * self.h}
        self.selected = "left"
        self.buttons = {}
        self.top = tk.Toplevel(root)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.geometry(f"{self.w}x{self.h}+{mon['x']}+{mon['y']}")
        self.canvas = tk.Canvas(self.top, width=self.w, height=self.h, highlightthickness=0, bg="black",
                                cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.font = max(14, self.h // 55)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        for key in ("Left", "Right", "Up", "Down"):
            self.top.bind(f"<{key}>", lambda e, k=key: self.nudge(k, 1))
            self.top.bind(f"<Shift-{key}>", lambda e, k=key: self.nudge(k, 10))
        self.top.bind("<Tab>", lambda e: self.cycle())
        self.top.bind("<Return>", lambda e: self.save())
        self.top.bind("<Escape>", lambda e: self.top.destroy())
        self.draw()
        self.top.after(100, self.top.focus_force)

    def insets(self):
        p = self.pos
        return clamp_insets({"left": p["left"] / self.w, "top": p["top"] / self.h,
                             "right": 1 - p["right"] / self.w, "bottom": 1 - p["bottom"] / self.h})

    def _limit(self, edge, value):
        lo_gap_x, lo_gap_y = MIN_VISIBLE * self.w, MIN_VISIBLE * self.h
        p = self.pos
        if edge == "left":
            return min(max(value, 0), MAX_COVER * self.w, p["right"] - lo_gap_x)
        if edge == "right":
            return max(min(value, self.w), (1 - MAX_COVER) * self.w, p["left"] + lo_gap_x)
        if edge == "top":
            return min(max(value, 0), MAX_COVER * self.h, p["bottom"] - lo_gap_y)
        return max(min(value, self.h), (1 - MAX_COVER) * self.h, p["top"] + lo_gap_y)

    def press(self, event):
        for name, (x0, y0, x1, y1) in self.buttons.items():
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.save() if name == "save" else self.top.destroy()
                return
        p = self.pos
        dist = {"left": abs(event.x - p["left"]), "right": abs(event.x - p["right"]),
                "top": abs(event.y - p["top"]), "bottom": abs(event.y - p["bottom"])}
        edge = min(dist, key=dist.get)
        if dist[edge] <= self.PICK:
            self.selected = edge
            self.drag(event)

    def drag(self, event):
        edge = self.selected
        self.pos[edge] = self._limit(edge, event.x if edge in ("left", "right") else event.y)
        self.draw()

    def nudge(self, key, step):
        edge = self.selected
        horizontal = edge in ("left", "right")
        if horizontal != (key in ("Left", "Right")):
            return
        delta = -step if key in ("Left", "Up") else step
        self.pos[edge] = self._limit(edge, self.pos[edge] + delta)
        self.draw()

    def cycle(self):
        self.selected = EDGES[(EDGES.index(self.selected) + 1) % len(EDGES)]
        self.draw()
        return "break"

    def save(self):
        self.on_save(self.insets())
        self.top.destroy()

    def draw(self):
        c, p, w, h = self.canvas, self.pos, self.w, self.h
        c.delete("all")
        c.create_rectangle(0, 0, w, h, fill="#5c0a0a", outline="")                       # covered part
        c.create_rectangle(p["left"], p["top"], p["right"], p["bottom"], fill="#14202c", outline="")
        for x in range(0, w, self.GRID):
            if p["left"] < x < p["right"]:
                c.create_line(x, p["top"], x, p["bottom"], fill="#25384a")
        for y in range(0, h, self.GRID):
            if p["top"] < y < p["bottom"]:
                c.create_line(p["left"], y, p["right"], y, fill="#25384a")
        lines = {"left": (p["left"], 0, p["left"], h), "right": (p["right"], 0, p["right"], h),
                 "top": (0, p["top"], w, p["top"]), "bottom": (0, p["bottom"], w, p["bottom"])}
        for edge, xy in lines.items():
            sel = edge == self.selected
            c.create_line(*xy, fill="#00e5ff" if sel else "#ffd400", width=6 if sel else 3)
        self._arrows()
        self._texts()

    def _arrows(self):
        """Triangles in the middle of each edge, pointing at the cover: the part that must just stay visible."""
        p, s = self.pos, max(18, self.font)
        cx, cy = (p["left"] + p["right"]) / 2, (p["top"] + p["bottom"]) / 2
        tips = {"left": [(p["left"], cy), (p["left"] + s, cy - s), (p["left"] + s, cy + s)],
                "right": [(p["right"], cy), (p["right"] - s, cy - s), (p["right"] - s, cy + s)],
                "top": [(cx, p["top"]), (cx - s, p["top"] + s), (cx + s, p["top"] + s)],
                "bottom": [(cx, p["bottom"]), (cx - s, p["bottom"] - s), (cx + s, p["bottom"] - s)]}
        for edge, pts in tips.items():
            self.canvas.create_polygon(*[v for pt in pts for v in pt],
                                       fill="#00e5ff" if edge == self.selected else "#ffd400")

    def _texts(self):
        c, p, f = self.canvas, self.pos, self.font
        cx, cy = (p["left"] + p["right"]) / 2, (p["top"] + p["bottom"]) / 2
        width = max(200, p["right"] - p["left"] - 4 * f)
        c.create_text(cx, cy - 4 * f, width=width, justify="center", fill="white", font=("Segoe UI", f), text=_(
            "Húzd a sárga vonalakat oda, ahol az asztal kerete takarni kezdi a kijelzőt: a vonal és a háromszög "
            "csúcsa még éppen látsszon. A piros rész a takart terület."))
        c.create_text(cx, cy - f, width=width, justify="center", fill="#9fb3c8", font=("Segoe UI", int(f * 0.75)),
                      text=_("Billentyűk: Tab – következő él, nyilak – mozgatás (Shift: 10 képpont), "
                             "Enter – mentés, Esc – mégse"))
        c.create_text(cx, cy + f, fill="#9fb3c8", font=("Segoe UI", int(f * 0.75)), text=_(
            "Takarás: bal {l} px, fent {t} px, jobb {r} px, lent {b} px").format(
            l=round(p["left"]), t=round(p["top"]), r=round(self.w - p["right"]), b=round(self.h - p["bottom"])))
        bw, bh, gap = 7 * f, int(2.2 * f), f
        y0 = cy + 2.5 * f
        for n, (name, label, color) in enumerate((("save", _("Mentés"), "#1f6aa5"), ("cancel", _("Mégse"), "#555"))):
            x0 = cx - bw - gap / 2 + n * (bw + gap)
            box = (x0, y0, x0 + bw, y0 + bh)
            c.create_rectangle(*box, fill=color, outline="")
            c.create_text(x0 + bw / 2, y0 + bh / 2, text=label, fill="white", font=("Segoe UI", f, "bold"))
            self.buttons[name] = box


class TableScreenDialog:
    """Which monitor is the table screen, and where its visible part is. on_change(entry or None) saves it."""

    def __init__(self, master, saved, on_change, icon=None):
        self.saved, self.on_change = saved, on_change
        self.mons = monitors()
        self.top = ctk.CTkToplevel(master)
        self.top.title(_("Asztali kijelző"))
        self.top.geometry("620x440")
        self.top.transient(master)
        if icon:
            self.top.after(250, lambda: self.top.iconbitmap(str(icon)))
        frame = ctk.CTkFrame(self.top, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=16, pady=16)
        ctk.CTkLabel(frame, justify="left", anchor="w", wraplength=580, text=_(
            "Ha a kijelző az asztalba van építve, a keret a széleit takarhatja, nem feltétlenül egyformán. "
            "Válaszd ki, melyik monitor az asztali kijelző, majd állítsd be a négy szélét. A játékok ezt megkapják, "
            "és csak a látható részre rajzolnak.")).pack(fill="x")
        self.choice = tk.IntVar(value=self._initial())
        monitor_box = ctk.CTkFrame(frame)
        monitor_box.pack(fill="x", pady=12)
        for n, mon in enumerate(self.mons):
            ctk.CTkRadioButton(monitor_box, text=monitor_label(n, mon), variable=self.choice, value=n).pack(
                anchor="w", padx=12, pady=4)
        if not self.mons:
            ctk.CTkLabel(monitor_box, text=_("Nem található monitor.")).pack(padx=12, pady=8)
        self.state = ctk.CTkLabel(frame, justify="left", anchor="w", wraplength=580, text="")
        self.state.pack(fill="x", pady=(0, 12))
        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.pack(fill="x", side="bottom")
        ctk.CTkButton(buttons, text=_("Azonosítás"), width=110, command=lambda: identify(self.top, self.mons)).pack(
            side="left")
        ctk.CTkButton(buttons, text=_("Szélek beállítása…"), width=150, command=self.calibrate,
                      state="normal" if self.mons else "disabled").pack(side="left", padx=8)
        ctk.CTkButton(buttons, text=_("Törlés"), width=90, fg_color="#555", command=self.clear).pack(side="left")
        ctk.CTkButton(buttons, text=_("Bezárás"), width=90, command=self.top.destroy).pack(side="right")
        self._show()

    def _initial(self):
        device = (self.saved or {}).get("device")
        return next((n for n, m in enumerate(self.mons) if m["device"] == device),
                    next((n for n, m in enumerate(self.mons) if not m["primary"]), 0))

    def _show(self):
        self.state.configure(text=describe(self.saved, self.mons))

    def calibrate(self):
        mon = self.mons[self.choice.get()]
        same = (self.saved or {}).get("device") == mon["device"]
        start = self.saved.get("insets") if same else DEFAULT_INSETS
        Calibrator(self.top, mon, start, on_save=lambda insets: self._saved(entry(mon, insets)))

    def _saved(self, value):
        self.saved = value
        self.on_change(value)
        self._show()

    def clear(self):
        self.saved = None
        self.on_change(None)
        self._show()
