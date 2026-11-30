"""Launcher window of the framework (CustomTkinter): logo on top, the installed games (plugins/) below.

    python core/launcher.py
"""

import ctypes
import sys

import customtkinter as ctk
from PIL import Image

import i18n
import plugins
from i18n import LANGUAGES, _

APP_ID = "ParaFactor.Board"
APP_ICON = plugins.CORE_DIR / "assets" / "icon.ico"   # core/indito/make_icon.py
ICON_BOX = (128, 96)
LOGO_MAX = (560, 160)
ERROR_FG = ("#b00020", "#ff6b6b")
DIM_FG = ("gray40", "gray65")


def fit(img, box):
    img = img.copy()
    img.thumbnail(box)
    return img


class Launcher:
    def __init__(self, root):
        self.root = root
        self.cfg = plugins.load_config()
        i18n.set_language(self.cfg.get("language"))

        root.title(self.cfg["name"])
        root.geometry("760x580")
        root.minsize(560, 380)
        root.bind("<F5>", lambda e: self.refresh())
        self.build()

    def build(self):
        for w in self.root.winfo_children():
            w.destroy()
        self._header()
        bar = ctk.CTkFrame(self.root, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(bar, text=_("Frissítés (F5)"), width=120, command=self.refresh).pack(side="right")
        names = {LANGUAGES[c]: c for c in LANGUAGES}
        lang = ctk.CTkOptionMenu(bar, values=list(names), width=120, command=lambda v: self.set_language(names[v]))
        lang.set(LANGUAGES[i18n.language()])
        lang.pack(side="right", padx=8)
        ctk.CTkLabel(bar, text=_("Nyelv:")).pack(side="right")
        self.status = ctk.CTkLabel(bar, text="", text_color=DIM_FG, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)

        self.list = ctk.CTkScrollableFrame(self.root, fg_color="transparent")
        self.list.pack(side="top", fill="both", expand=True, padx=10, pady=(4, 8))
        self.refresh()

    def set_language(self, code):
        """Saved to config.json; the games started from now on get it as KERET_LANG."""
        i18n.set_language(code)
        plugins.save_config_value("language", code)
        self.cfg["language"] = code
        self.root.after_idle(self.build)   # the option menu that called us is destroyed by build()

    def _header(self):
        head = ctk.CTkFrame(self.root, fg_color="transparent")
        head.pack(side="top", fill="x", padx=16, pady=(18, 8))
        logo = plugins.CORE_DIR / self.cfg.get("logo", "")
        if self.cfg.get("logo") and logo.is_file():
            img = fit(Image.open(logo), LOGO_MAX)
            ctk.CTkLabel(head, text="", image=ctk.CTkImage(img, img, size=img.size)).pack()
        else:
            ctk.CTkLabel(head, text=self.cfg["name"], font=ctk.CTkFont(size=30, weight="bold")).pack()

    def refresh(self):
        for w in self.list.winfo_children():
            w.destroy()
        found = plugins.discover()
        if not found:
            ctk.CTkLabel(self.list, text=_("Nincs telepített játék.\nMásold a játék mappáját ide: {path}").format(path=plugins.PLUGINS_DIR),
                         text_color=DIM_FG, justify="center").pack(pady=40)
        for p in found:
            self._card(p)
        broken = sum(not p.ok for p in found)
        self.status.configure(text=_("{n} játék").format(n=len(found)) + (_(", ebből {n} hibás").format(n=broken) if broken else ""))

    def _card(self, p):
        card = ctk.CTkFrame(self.list, corner_radius=12)
        card.pack(fill="x", padx=6, pady=6)
        card.columnconfigure(1, weight=1)

        icon = ctk.CTkLabel(card, text="", width=ICON_BOX[0], height=ICON_BOX[1])
        if p.icon:
            try:
                img = fit(Image.open(p.icon), ICON_BOX)
                if not p.ok:
                    img = img.convert("L").convert("RGB")
                icon.configure(image=ctk.CTkImage(img, img, size=img.size))
            except OSError:
                pass
        icon.grid(row=0, column=0, rowspan=3, sticky="nw", padx=12, pady=12)

        ctk.CTkLabel(card, text=p.name, font=ctk.CTkFont(size=17, weight="bold"), anchor="w",
                     text_color=None if p.ok else DIM_FG).grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(12, 0))
        text = p.description if p.ok else _("Nem indítható: ") + "; ".join(p.errors)
        desc = ctk.CTkLabel(card, text=text, anchor="w", justify="left", text_color=DIM_FG if p.ok else ERROR_FG)
        desc.grid(row=1, column=1, sticky="ew", padx=(0, 12))
        card.bind("<Configure>", lambda e: desc.configure(wraplength=max(200, e.width - ICON_BOX[0] - 60)))

        if not p.actions:   # an empty CTkFrame would keep its default 200 px height
            desc.grid_configure(pady=(0, 12))
            return
        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=2, column=1, sticky="w", pady=(8, 12))
        for a in sorted(p.actions, key=lambda a: not a.default):
            ctk.CTkButton(buttons, text=a.label, width=110, command=lambda a=a: self.start(p, a),
                          state="normal" if p.ok else "disabled").pack(side="left", padx=(0, 8))

        if p.ok and p.default_action:
            for w in (card, icon):
                w.bind("<Double-Button-1>", lambda e: self.start(p, p.default_action))

    def start(self, p, a):
        try:
            plugins.launch(p, a)
            self.status.configure(text=_("Elindítva: {name} – {action}").format(name=p.name, action=a.label))
        except OSError as e:
            self.status.configure(text=_("Nem sikerült elindítani ({name} – {action}): {error}").format(name=p.name, action=a.label, error=e))


def main():
    if sys.platform == "win32":   # own taskbar group and icon instead of pythonw.exe's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    ctk.set_appearance_mode(plugins.load_config().get("appearance", "dark"))
    root = ctk.CTk()
    if APP_ICON.is_file():
        root.iconbitmap(default=str(APP_ICON))
    Launcher(root)
    root.mainloop()


if __name__ == "__main__":
    main()
