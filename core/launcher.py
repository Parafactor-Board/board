"""Launcher window of the framework (CustomTkinter): logo on top, the installed games (plugins/) below.
Updates of the framework and the plugins come from GitHub Releases (updater.py), checked in the background.

    python core/launcher.py
"""

import ctypes
import subprocess
import sys
import threading
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

import i18n
import plugin_transfer
import plugins
import services
import table_screen
import updater
from i18n import LANGUAGES, _

APP_ID = "ParaFactor.Board"
APP_ICON = plugins.CORE_DIR / "assets" / "icon.ico"   # core/indito/make_icon.py
ICON_BOX = (128, 96)
LOGO_MAX = (560, 160)
BUTTON_GAP = 8
ERROR_FG = ("#b00020", "#ff6b6b")
STATE_FG = {"ok": ("#2e7d32", "#66bb6a"), "warn": ("#b26a00", "#ffb74d"), "error": ERROR_FG}
WATCH_MS = 1500
DIM_FG = ("gray40", "gray65")
UPDATE_FG = ("#2e7d32", "#2e7d32")
UPDATE_HOVER = ("#1b5e20", "#1b5e20")


def fit(img, box):
    img = img.copy()
    img.thumbnail(box)
    return img


def text_width(text, size=None, pad=40):
    """Pixel width of a button label, so a long translation is not clipped."""
    font = ctk.CTkFont(size=size) if size else ctk.CTkFont()
    return font.measure(text) + pad


def flow(frame, gap=BUTTON_GAP):
    """Lay the frame's children left to right and wrap onto the next line when the row runs out of width.

    Grid would make every column as wide as its widest row, so a long button on the next line
    pushed the row above it past the edge. place() keeps each button at its own width.
    """
    seen = {"sig": None}

    def layout(event=None):
        if not frame.winfo_exists():
            return
        if event is not None and event.widget is not frame:
            return
        width = frame.winfo_width()
        if width < 40:
            frame.after(50, layout)   # the frame has no real width until it is on screen
            return
        logical = frame._reverse_widget_scaling
        room = logical(width)
        x = y = row_h = 0
        placed = []
        for child in frame.winfo_children():
            w = logical(child.winfo_reqwidth())
            h = logical(child.winfo_reqheight())
            if x and x + w > room:
                y += row_h + gap
                x = 0
                row_h = 0
            placed.append((child, x, y))
            x += w + gap
            row_h = max(row_h, h)
        height = y + row_h
        sig = (room, height, tuple((id(c), px, py) for c, px, py in placed))
        if sig == seen["sig"]:
            return
        seen["sig"] = sig
        for child, px, py in placed:
            child.place(x=px, y=py)
        frame.configure(height=height)

    # CTkFrame.bind listens on the inner canvas, where event.widget is not the frame.
    tk.Frame.bind(frame, "<Configure>", layout, add="+")
    frame.after_idle(layout)


def run_in_background(root, work, on_done, on_error):
    """work() in a thread; on_done(result) / on_error(exc) back on the Tk thread (Tk calls are not thread-safe,
    so the thread only fills the box and the Tk thread polls it)."""
    box = []

    def target():
        try:
            box.append((on_done, work()))
        except Exception as e:   # network, zip and file errors all end up in the status line
            box.append((on_error, e))

    def poll():
        if box:
            callback, value = box[0]
            callback(value)
        else:
            root.after(100, poll)

    threading.Thread(target=target, daemon=True).start()
    root.after(100, poll)


class Launcher:
    def __init__(self, root):
        self.root = root
        self.cfg = plugins.load_config()
        i18n.set_language(self.cfg.get("language"))
        self.version = updater.read_version_file(plugins.APP_DIR)
        self.dev = updater.is_dev_copy(plugins.APP_DIR)
        self.framework_release = None
        self.plugin_releases = {}      # repo -> latest Release
        self.busy = False
        self.transferring = False
        self.found = []
        self.action_status = {}        # plugin folder -> {action id: (state, text)} from its status script
        self.status_busy, self.status_again = set(), set()
        self.running = []              # (plugin, Popen) of started actions whose plugin reports a status

        root.title(self.cfg["name"])
        root.geometry("1040x620")
        root.minsize(760, 420)   # the bottom row of buttons fits in every language
        root.bind("<F5>", lambda e: self.refresh())
        root.protocol("WM_DELETE_WINDOW", lambda: None if self.transferring else root.destroy())
        self.build()
        if self.cfg.get("check_updates", True):   # the only network access the launcher makes on its own
            root.after(500, self.check_updates)

    def build(self):
        for w in self.root.winfo_children():
            w.destroy()
        self._header()
        bar = ctk.CTkFrame(self.root, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        self.status = ctk.CTkLabel(bar, text="", text_color=DIM_FG, anchor="w", justify="left", wraplength=700)
        self.status.pack(side="top", fill="x", pady=(0, 6))

        def fit_status(event, bar=bar):
            if event.widget is bar:
                wrap = max(200, round(bar._reverse_widget_scaling(event.width)) - 8)
                self.status.configure(wraplength=wrap)

        tk.Frame.bind(bar, "<Configure>", fit_status, add="+")
        controls = ctk.CTkFrame(bar, fg_color="transparent")
        controls.pack(side="top", fill="x")
        ctk.CTkButton(controls, text=_("Frissítés (F5)"), width=text_width(_("Frissítés (F5)")),
                      command=self.refresh).pack(side="right")
        names = {LANGUAGES[c]: c for c in LANGUAGES}
        lang = ctk.CTkOptionMenu(controls, values=list(names), width=120, command=lambda v: self.set_language(names[v]))
        lang.set(LANGUAGES[i18n.language()])
        lang.pack(side="right", padx=8)
        ctk.CTkLabel(controls, text=_("Nyelv:")).pack(side="right")
        install = _("Játékok telepítése…")
        ctk.CTkButton(controls, text=install, width=text_width(install),
                      command=lambda: InstallDialog(self)).pack(side="right", padx=(0, 12))
        screen = _("Asztali kijelző…")
        ctk.CTkButton(controls, text=screen, width=text_width(screen),
                      command=self.open_table_screen).pack(side="right", padx=(0, 8))
        keys = _("Szolgáltatások…")
        ctk.CTkButton(controls, text=keys, width=text_width(keys),
                      command=self.open_services).pack(side="right", padx=(0, 8))

        self.body = ctk.CTkFrame(self.root, fg_color="transparent")
        self.body.pack(side="top", fill="both", expand=True, padx=10, pady=(4, 8))
        self.list = ctk.CTkScrollableFrame(self.body, fg_color="transparent")
        self.list.pack(fill="both", expand=True)
        self.banner = None
        self._banner()
        self.refresh()

    def open_table_screen(self):
        def changed(value):
            plugins.save_config_value("table_screen", value)
            self.cfg["table_screen"] = value
            self.status.configure(text=_("Asztali kijelző mentve; az ezután indított játékok már ezt kapják.")
                                  if value else _("Asztali kijelző törölve."))
        table_screen.TableScreenDialog(self.root, self.cfg.get("table_screen"), changed,
                                       icon=APP_ICON if APP_ICON.is_file() else None)

    def open_services(self):
        """The keys and addresses every installed game shares; the games read them when they need them."""
        services.ServicesDialog(self.root, plugins.ROOT, self.found,
                                lambda: self.status.configure(text=_("Szolgáltatások mentve.")),
                                icon=APP_ICON if APP_ICON.is_file() else None)

    def set_language(self, code):
        """Saved to config.json; the games started from now on get it as KERET_LANG."""
        i18n.set_language(code)
        plugins.save_config_value("language", code)
        self.cfg["language"] = code
        self.root.after_idle(self.build)   # the option menu that called us is destroyed by build()

    def _header(self):
        head = ctk.CTkFrame(self.root, fg_color="transparent")
        head.pack(side="top", fill="x", padx=16, pady=(18, 4))
        logo = plugins.CORE_DIR / self.cfg.get("logo", "")
        if self.cfg.get("logo") and logo.is_file():
            img = fit(Image.open(logo), LOGO_MAX)
            ctk.CTkLabel(head, text="", image=ctk.CTkImage(img, img, size=img.size)).pack()
        else:
            ctk.CTkLabel(head, text=self.cfg["name"], font=ctk.CTkFont(size=30, weight="bold")).pack()
        version = _("Verzió: {v}").format(v=self.version or "–")
        if self.dev:
            version += " · " + _("fejlesztői példány (git)")
        ctk.CTkLabel(head, text=version, text_color=DIM_FG, font=ctk.CTkFont(size=12)).pack()

    def _banner(self):
        """The 'new version' strip between the header and the list, only while an update is available."""
        rel = self.framework_release
        if self.banner is not None:
            self.banner.destroy()
            self.banner = None
        if rel is None or self.dev or not updater.is_newer(rel.version, self.version):
            return
        self.banner = ctk.CTkFrame(self.root, fg_color=UPDATE_FG, corner_radius=10)
        self.banner.pack(side="top", fill="x", padx=16, pady=(4, 0), before=self.body)
        ctk.CTkLabel(self.banner, text=_("Új verzió érhető el: {v}").format(v=rel.version), text_color="white",
                     font=ctk.CTkFont(weight="bold")).pack(side="left", padx=12, pady=8)
        ctk.CTkButton(self.banner, text=_("Frissítés most"), width=130, fg_color="white", text_color="#1b5e20",
                      hover_color="#e8f5e9", command=self.update_framework).pack(side="right", padx=8, pady=8)

    def refresh(self):
        if self.transferring:
            return
        found = self.found = plugins.discover()
        self._draw()
        broken = sum(not p.ok for p in found)
        self.status.configure(text=_("{n} játék").format(n=len(found)) + (_(", ebből {n} hibás").format(n=broken) if broken else ""))
        for p in found:
            if p.ok and p.status is not None:
                self.check_status(p)

    def _draw(self):
        for w in self.list.winfo_children():
            w.destroy()
        if not self.found:
            ctk.CTkLabel(self.list, text=_("Nincs telepített játék.\nMásold a játék mappáját ide: {path}").format(path=plugins.PLUGINS_DIR),
                         text_color=DIM_FG, justify="center").pack(pady=40)
        for p in self.found:
            self._card(p)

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

        title = ctk.CTkLabel(card, text=p.name, font=ctk.CTkFont(size=17, weight="bold"), anchor="w",
                             justify="left", text_color=None if p.ok else DIM_FG)
        title.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(12, 0))
        if p.ok and plugin_transfer.supported(p):
            transfer = ctk.CTkFrame(card, fg_color="transparent")
            transfer.grid(row=0, column=2, sticky="ne", padx=(0, 12), pady=(10, 0))
            for importing, label in ((False, _("Export…")), (True, _("Import…"))):
                ctk.CTkButton(transfer, text=label, width=text_width(label, pad=24), height=26,
                              fg_color="transparent", border_width=1, border_color=("gray65", "gray42"),
                              text_color=("gray20", "gray90"), hover_color=("gray81", "gray28"),
                              command=lambda mode=importing: self.transfer(p, mode)).pack(side="left", padx=(6, 0))
        text = p.description if p.ok else _("Nem indítható: ") + "; ".join(p.errors)
        desc = ctk.CTkLabel(card, text=text, anchor="w", justify="left", text_color=DIM_FG if p.ok else ERROR_FG)
        desc.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(0, 12))

        def fit_label(event, label):
            if event.widget is not label:
                return
            wrap = max(120, round(label._reverse_widget_scaling(event.width)))
            if label.cget("wraplength") != wrap:
                label.configure(wraplength=wrap)

        tk.Frame.bind(title, "<Configure>", lambda e, label=title: fit_label(e, label), add="+")
        tk.Frame.bind(desc, "<Configure>", lambda e, label=desc: fit_label(e, label), add="+")

        update = self.plugin_update(p)
        if not p.actions and update is None:   # an empty CTkFrame would keep its default 200 px height
            desc.grid_configure(pady=(0, 12))
            return
        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 12), pady=(8, 6))
        status = self.action_status.get(str(p.path), {}) if p.ok else {}
        for a in sorted(p.actions, key=lambda a: not a.default):
            col = ctk.CTkFrame(buttons, fg_color="transparent")
            width = text_width(a.label)
            ctk.CTkButton(col, text=a.label, width=width, command=lambda a=a: self.start(p, a),
                          state="normal" if p.ok else "disabled").pack(anchor="w")
            if a.id in status:
                state, text = status[a.id]
                ctk.CTkLabel(col, text=text, text_color=STATE_FG[state], font=ctk.CTkFont(size=11), anchor="w",
                             justify="left", wraplength=max(width, min(260, text_width(text, 11, pad=4)))).pack(
                    anchor="w", pady=(2, 0))
        if update is not None:
            label = _("Frissítés: {v}").format(v=update.version)
            ctk.CTkButton(buttons, text=label, width=text_width(label), fg_color=UPDATE_FG,
                          hover_color=UPDATE_HOVER, command=lambda: self.install_plugin(update, p.name, ask=True))
        flow(buttons)

        if p.ok and p.default_action:
            for w in (card, icon):
                w.bind("<Double-Button-1>", lambda e: self.start(p, p.default_action))

    def plugin_update(self, p):
        rel = self.plugin_releases.get(p.repo)
        if rel is None or updater.is_dev_copy(p.path) or not updater.is_newer(rel.version, p.version):
            return None
        return rel

    def start(self, p, a):
        if self.transferring:
            return
        try:
            proc = plugins.launch(p, a)
            self.status.configure(text=_("Elindítva: {name} – {action}").format(name=p.name, action=a.label))
        except OSError as e:
            self.status.configure(text=_("Nem sikerült elindítani ({name} – {action}): {error}").format(name=p.name, action=a.label, error=e))
            return
        if p.status is not None:
            self.running.append((p, proc))
            if len(self.running) == 1:
                self.root.after(WATCH_MS, self._watch)

    def _watch(self):
        """When a started action ends (e.g. the mod installer), its plugin's status is read again."""
        ended = [(p, proc) for p, proc in self.running if proc.poll() is not None]
        self.running = [(p, proc) for p, proc in self.running if proc.poll() is None]
        for p in {str(p.path): p for p, _proc in ended}.values():
            self.check_status(p)
        if self.running:
            self.root.after(WATCH_MS, self._watch)

    def check_status(self, p):
        """Runs the plugin's status script in the background and redraws the cards with its answer."""
        key = str(p.path)
        if key in self.status_busy:
            self.status_again.add(key)
            return
        self.status_busy.add(key)

        def finish(result):
            self.status_busy.discard(key)
            if result is not None:
                self.action_status[key] = result
                self._draw()
            if key in self.status_again:
                self.status_again.discard(key)
                self.check_status(p)

        def failed(e):
            self.status.configure(text=_("Nem sikerült lekérdezni az állapotot ({name}): {error}").format(name=p.name, error=e))
            finish(None)

        run_in_background(self.root, lambda: plugins.read_status(p), finish, failed)

    def transfer(self, p, importing):
        if self.busy:
            return
        title = (_("Import…") if importing else _("Export…")) + " – " + p.name
        if any(game.path == p.path and proc.poll() is None for game, proc in self.running):
            messagebox.showwarning(title, _("Előbb zárd be a játékot és a hozzá tartozó ablakokat."), parent=self.root)
            return
        options = dict(parent=self.root, title=title, filetypes=[(_("Játékadatok"), "*.zip")])
        if importing:
            path = filedialog.askopenfilename(**options)
            if not path or not messagebox.askyesno(
                    title, _("Csak saját, megbízható csomagot válassz. Zárd be a játékot és az Útitársat.\n\n"
                             "Az azonos nevű fájlok és adatbázisok helyére az importáltak kerülnek. "
                             "Az eredetiekről biztonsági másolat készül. Folytatod?"),
                    default="no", parent=self.root):
                return
        else:
            path = filedialog.asksaveasfilename(**options, defaultextension=".zip",
                                                initialfile=f"{p.id}-{date.today()}.zip")
            if not path:
                return
        self.busy = self.transferring = True
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        dialog.grab_set()
        ctk.CTkLabel(dialog, text=p.name, font=ctk.CTkFont(size=16, weight="bold"),
                     wraplength=420).pack(padx=24, pady=(20, 6))
        label = _("Importálás…") if importing else _("Exportálás…")
        status = ctk.CTkLabel(dialog, text=label)
        status.pack()
        bar = ctk.CTkProgressBar(dialog, width=400)
        bar.pack(padx=24, pady=(8, 22))
        bar.set(0)
        fraction = 0

        def progress(value):
            nonlocal fraction
            fraction = value

        def update():
            if dialog.winfo_exists():
                status.configure(text=f"{label}  {fraction:.0%}")
                bar.set(fraction)
                self.root.after(150, update)

        def finish(result=None, error=None):
            self.busy = self.transferring = False
            dialog.destroy()
            if error is not None:
                messagebox.showerror(title, _("Nem sikerült: {error}").format(error=error), parent=self.root)
                return
            if importing:
                self.refresh()
            note = _("Kész: {n} fájl.").format(n=result.count)
            if not importing:
                note += f"\n{path}\n\n" + _("A csomag nem tartalmaz API-kulcsokat és jelszavakat.")
            if result.backup:
                note += "\n\n" + _("A lecserélt fájlok mentése:") + f"\n{result.backup}"
            if result.missing:
                note += "\n\n" + _("Hiányzó forrásfájlok: {n}.").format(n=result.missing)
            show = messagebox.showwarning if result.missing else messagebox.showinfo
            show(title, note, parent=self.root)

        update()
        transfer = plugin_transfer.import_data if importing else plugin_transfer.export_data
        run_in_background(self.root, lambda: transfer(p, plugins.ROOT, path, progress),
                          finish, lambda exc: finish(error=exc))

    # --- updates -------------------------------------------------------------------------------------------

    def check_updates(self):
        repos = [p.repo for p in plugins.discover() if p.repo and not updater.is_dev_copy(p.path)]

        def work():
            framework = None if self.dev else updater.latest_release(self.cfg["update_repo"])
            return framework, {r: rel for r in repos if (rel := updater.latest_release(r)) is not None}

        def done(result):
            self.framework_release, self.plugin_releases = result
            self._banner()
            self.refresh()

        run_in_background(self.root, work, done, lambda e: self.status.configure(
            text=_("Nem sikerült ellenőrizni a frissítéseket: {error}").format(error=e)))

    def _guard(self):
        if self.busy:
            return False
        self.busy = True
        self.status.configure(text=_("Letöltés és telepítés…"))
        return True

    def _failed(self, e):
        self.busy = False
        self.status.configure(text=_("Nem sikerült: {error}").format(error=e))

    def update_framework(self):
        rel = self.framework_release
        if not messagebox.askyesno(_("Frissítés"), _("A keret frissül erre: {v}. A program utána újraindul. Folytatod?")
                                   .format(v=rel.version), parent=self.root) or not self._guard():
            return
        installed = plugins.INSTALLED
        run_in_background(self.root, lambda: updater.update_framework(plugins.APP_DIR, rel, installed),
                          lambda _r: self.root.destroy() if installed else self.restart(), self._failed)

    def restart(self):
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=plugins.APP_DIR)
        self.root.destroy()

    def install_plugin(self, rel, name, ask=False, then=None):
        if ask and not messagebox.askyesno(_("Frissítés"), _("{name} frissül erre: {v}. Folytatod?")
                                           .format(name=name, v=rel.version), parent=self.root):
            return
        if not self._guard():
            return

        def done(_folder):
            self.busy = False
            self.plugin_releases[rel.repo] = rel
            self.refresh()
            self.status.configure(text=_("Kész: {name} {v}").format(name=name, v=rel.version))
            if then:
                then()
        run_in_background(self.root, lambda: updater.install_plugin(plugins.PLUGINS_DIR, rel), done, self._failed)


class InstallDialog:
    """Installable games: the plugin repos of the organization (topic) with their latest release."""

    def __init__(self, app):
        self.app = app
        self.top = ctk.CTkToplevel(app.root)
        self.top.title(_("Játékok telepítése"))
        self.top.geometry("600x420")
        self.top.transient(app.root)
        if APP_ICON.is_file():   # CTkToplevel sets its own icon after ~200 ms
            self.top.after(250, lambda: self.top.iconbitmap(str(APP_ICON)))
        self.list = ctk.CTkScrollableFrame(self.top, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=10, pady=10)
        self.load()

    def message(self, text, color=DIM_FG):
        if not self.top.winfo_exists():
            return
        for w in self.list.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.list, text=text, text_color=color, wraplength=520).pack(pady=40)

    def load(self):
        self.message(_("Betöltés…"))
        cfg = self.app.cfg

        def work():
            repos = updater.catalog(cfg["plugin_org"], cfg["plugin_topic"])
            return [(repo, desc, updater.latest_release(repo)) for repo, desc in repos]

        run_in_background(self.app.root, work, self.show, lambda e: self.message(
            _("Nem sikerült: {error}").format(error=e), ERROR_FG))

    def show(self, entries):
        if not self.top.winfo_exists():
            return
        for w in self.list.winfo_children():
            w.destroy()
        if not entries:
            self.message(_("Nincs elérhető játék."))
            return
        installed = {p.repo: p for p in plugins.discover() if p.repo}
        for repo, desc, rel in entries:
            row = ctk.CTkFrame(self.list, corner_radius=10)
            row.pack(fill="x", padx=4, pady=4)
            row.columnconfigure(0, weight=1)
            name = repo.split("/")[-1]
            ctk.CTkLabel(row, text=name, font=ctk.CTkFont(size=15, weight="bold"), anchor="w").grid(
                row=0, column=0, sticky="ew", padx=12, pady=(8, 0))
            ctk.CTkLabel(row, text=desc, text_color=DIM_FG, anchor="w", justify="left", wraplength=380).grid(
                row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
            text, state, command = self.button(installed.get(repo), rel, name)
            ctk.CTkButton(row, text=text, width=text_width(text), state=state, command=command).grid(
                row=0, column=1, rowspan=2, padx=12)

    def button(self, plugin, rel, name):
        if plugin is not None and updater.is_dev_copy(plugin.path):
            return _("fejlesztői példány (git)"), "disabled", None
        if rel is None:
            return _("Nincs kiadás"), "disabled", None
        if plugin is None:
            return _("Telepítés"), "normal", lambda: self.app.install_plugin(rel, name, then=self.load)
        if updater.is_newer(rel.version, plugin.version):
            return _("Frissítés: {v}").format(v=rel.version), "normal", lambda: self.app.install_plugin(rel, name, then=self.load)
        return _("Telepítve ({v})").format(v=plugin.version or "–"), "disabled", None


def main():
    # 26.12.09001 turned truststore on globally in the .venv with this file, which breaks pip (plugin packages)
    (Path(sys.prefix) / "Lib" / "site-packages" / "parafactor_truststore.pth").unlink(missing_ok=True)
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
