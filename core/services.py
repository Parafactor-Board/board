"""Keys and addresses of external services (speech, AI), kept once for every game.

A plugin lists what it uses in plugin.json ("services", plugins.py). The Services window shows the union by service
id, so every game naming "openai" shares one key, and a new game or provider needs no change here. The values live
in userdata/services.json under the data folder:

    {"openai": {"key": "..."}, "xtts": {"url": "http://127.0.0.1:8020"}}

Plugins read that file themselves (KERET_ROOT/userdata/services.json); a missing value means the plugin's own
default. It is our own plain file rather than an operating system keyring, so it works the same on every system:
the keys in it are as private as the user's data folder. It is never part of a game's export archive.
"""

import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox
from urllib.parse import urlsplit

import customtkinter as ctk

from i18n import _
from plugins import Field, Service

FILE = "services.json"
FORMAT = "ParaFactor Board services / 1"
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
MAX_LENGTH = 2000
DIM_FG = ("gray40", "gray65")
ERROR_FG = ("#b00020", "#ff6b6b")


def store_path(root):
    return Path(root) / "userdata" / FILE


def clean(data):
    """Only {service id: {field id: text}}; whatever else a hand-edited or imported file holds is dropped."""
    found = {}
    if isinstance(data, dict):
        for service, fields in data.items():
            if isinstance(service, str) and ID.fullmatch(service) and isinstance(fields, dict):
                kept = {name: value.strip() for name, value in fields.items()
                        if isinstance(name, str) and ID.fullmatch(name) and isinstance(value, str)
                        and value.strip() and len(value) <= MAX_LENGTH and value.isprintable()}
                if kept:
                    found[service] = kept
    return found


def load(root):
    try:
        return clean(json.loads(store_path(root).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def save(root, data):
    """The old file stays until the new one is complete. Only the owner may read it where the system has such modes."""
    path = store_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix="services-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(clean(data), out, ensure_ascii=False, indent=2)
        os.chmod(temp, 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def catalog(found):
    """[(Service, [names of the games using it])] of the working plugins, merged by service id.
    The first game to name a field decides its label and default; later games only add fields."""
    merged = {}
    for plugin in found:
        if not plugin.ok:
            continue
        for service in plugin.services:
            if service.id not in merged:
                merged[service.id] = (Service(service.id, service.name), [])
            entry, users = merged[service.id]
            users.append(plugin.name)
            known = {f.id for f in entry.fields}
            entry.fields.extend(f for f in service.fields if f.id not in known)
    return sorted(merged.values(), key=lambda pair: pair[0].name.casefold())


def check(field, value):
    """The value as it is stored; ValueError with a reason the window can show."""
    value = value.strip()
    if field.id == "url":
        try:
            url = urlsplit(value)
            valid = (url.scheme in ("http", "https") and url.hostname and url.username is None
                     and not url.query and not url.fragment and url.port != 0 and not any(c.isspace() for c in value))
        except ValueError:
            valid = False
        if not valid:
            raise ValueError(_("HTTP(S)-címet adj meg, jelszó és paraméterek nélkül."))
        value = value.rstrip("/")
    elif field.secret and (not value.isascii() or " " in value):
        raise ValueError(_("A kulcsban nem lehet szóköz vagy ékezetes betű."))
    if not value or len(value) > MAX_LENGTH or not value.isprintable():
        raise ValueError(_("Túl hosszú vagy hibás érték."))
    return value


def public(data, entries):
    """Only what an installed game declares as not secret; a field nobody describes might be a key."""
    plain = {(service.id, f.id) for service, _users in entries for f in service.fields if not f.secret}
    return clean({service: {name: value for name, value in fields.items() if (service, name) in plain}
                  for service, fields in data.items()})


def merge(data, new):
    return {**data, **{service: {**data.get(service, {}), **fields} for service, fields in new.items()}}


def export_file(path, data):
    Path(path).write_text(json.dumps({"format": FORMAT, "services": clean(data)}, ensure_ascii=False, indent=2),
                          encoding="utf-8")


def import_file(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(_("Sérült vagy ismeretlen fájl.")) from exc
    found = clean(data.get("services")) if isinstance(data, dict) and data.get("format") == FORMAT else {}
    if not found:
        raise ValueError(_("Sérült vagy ismeretlen fájl."))
    # an address decides where a game sends its key, so a file gets no more freedom than the form
    return {service: {name: check(Field(name, name), value) for name, value in fields.items()}
            for service, fields in found.items()}


def _quiet_button(parent, text, command, width=96, **options):
    return ctk.CTkButton(parent, text=text, width=width, command=command, fg_color="transparent", border_width=1,
                         border_color=("gray65", "gray42"), text_color=("gray20", "gray90"),
                         hover_color=("gray81", "gray28"), **options)


class ServicesDialog:
    """One entry per service of the installed games. Nothing is written until Save, Export… or Import…."""

    def __init__(self, parent, root, found, on_saved=lambda: None, icon=None):
        self.root, self.found, self.on_saved = root, found, on_saved
        self.top = ctk.CTkToplevel(parent)
        self.top.title(_("Szolgáltatások"))
        self.top.geometry("660x560")
        self.top.minsize(520, 360)
        self.top.transient(parent)
        if icon:   # CTkToplevel sets its own icon after ~200 ms
            self.top.after(250, lambda: self.top.winfo_exists() and self.top.iconbitmap(str(icon)))
        footer = ctk.CTkFrame(self.top, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=14, pady=(4, 12))
        _quiet_button(footer, _("Export…"), self.export).pack(side="left", padx=(0, 8))
        _quiet_button(footer, _("Import…"), self.load_file).pack(side="left")
        ctk.CTkButton(footer, text=_("Mentés"), width=110, command=self.close).pack(side="right")
        _quiet_button(footer, _("Mégse"), self.top.destroy, width=100).pack(side="right", padx=8)
        self.status = ctk.CTkLabel(self.top, text="", anchor="w", justify="left", wraplength=620)
        self.status.pack(side="bottom", fill="x", padx=16)
        note = _("Egy kulcsot és címet csak egyszer kell megadni, minden játék ezt használja. "
                 "Olvasható formában tároljuk a saját adatmappádban:") + f"\n{store_path(root)}"
        ctk.CTkLabel(self.top, text=note, text_color=DIM_FG, anchor="w", justify="left", wraplength=620).pack(
            side="top", fill="x", padx=16, pady=(12, 4))
        self.list = ctk.CTkScrollableFrame(self.top, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=8, pady=4)
        self.build()

    def build(self):
        for child in self.list.winfo_children():
            child.destroy()
        self.entries, self.cleared = [], set()
        self.catalog = catalog(self.found)
        saved = load(self.root)
        if not self.catalog:
            ctk.CTkLabel(self.list, text=_("A telepített játékok nem használnak külső szolgáltatást."),
                         text_color=DIM_FG).pack(pady=40)
        for service, users in self.catalog:
            box = ctk.CTkFrame(self.list, corner_radius=10)
            box.pack(fill="x", padx=4, pady=5)
            box.columnconfigure(1, weight=1)
            ctk.CTkLabel(box, text=service.name, font=ctk.CTkFont(size=15, weight="bold"), anchor="w").grid(
                row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(8, 0))
            ctk.CTkLabel(box, text=_("Használja: {names}").format(names=", ".join(users)), text_color=DIM_FG,
                         anchor="w", justify="left", wraplength=560).grid(
                row=1, column=0, columnspan=3, sticky="ew", padx=12)
            for row, f in enumerate(service.fields, 2):
                value = saved.get(service.id, {}).get(f.id, "")
                ctk.CTkLabel(box, text=f.label, anchor="w").grid(row=row, column=0, sticky="w", padx=(12, 8), pady=5)
                hint = (_("Megadva. Cseréhez írj be újat.") if value else _("Nincs megadva.")) if f.secret else f.default
                entry = ctk.CTkEntry(box, show="•" if f.secret else "", placeholder_text=hint, exportselection=False)
                entry.grid(row=row, column=1, sticky="ew", pady=5, padx=(0, 12), columnspan=1 if f.secret else 2)
                if f.secret:
                    _quiet_button(box, _("Törlés"), lambda key=(service.id, f.id), entry=entry: self.clear(key, entry),
                                  width=70, state="normal" if value else "disabled").grid(
                        row=row, column=2, padx=(0, 12))
                elif value:
                    entry.insert(0, value)
                self.entries.append((service, f, entry))
            ctk.CTkFrame(box, height=4, fg_color="transparent").grid(row=len(service.fields) + 2, column=0)

    def clear(self, key, entry):
        self.cleared.add(key)
        entry.delete(0, "end")
        entry.configure(placeholder_text=_("Nincs megadva."))
        self.top.focus_set()   # the placeholder is only drawn while the entry is not being edited

    def message(self, text, error=False):
        self.status.configure(text=text, text_color=ERROR_FG if error else DIM_FG)

    def apply(self):
        """Save the form. An empty key keeps the stored one unless Clear was pressed; an empty address means the default."""
        data = load(self.root)
        for service, f, entry in self.entries:
            text = entry.get().strip()
            values = data.setdefault(service.id, {})
            try:
                if text:
                    values[f.id] = check(f, text)
                elif not f.secret or (service.id, f.id) in self.cleared:
                    values.pop(f.id, None)
            except ValueError as exc:
                self.message(f"{service.name} – {f.label}: {exc}", error=True)
                entry.focus_set()
                return False
        try:
            save(self.root, data)
        except OSError as exc:
            self.message(_("Nem sikerült: {error}").format(error=exc), error=True)
            return False
        self.on_saved()
        return True

    def close(self):
        if self.apply():
            self.top.destroy()

    def export(self):
        if not self.apply():
            return
        data = load(self.root)
        if not data:
            self.message(_("Még nincs mit exportálni."))
            return
        title = _("Szolgáltatások") + " – " + _("Export…")
        secrets = messagebox.askyesnocancel(
            title, _("A kulcsok és jelszavak is kerüljenek a fájlba?\n\nOlvashatóan szerepelnek benne, ezért "
                     "csak biztonságos helyre mentsd, és az importálás után töröld."), default="no", parent=self.top)
        if secrets is None:
            return
        if not secrets:
            data = public(data, self.catalog)
            if not data:
                self.message(_("Még nincs mit exportálni."))
                return
        path = filedialog.asksaveasfilename(parent=self.top, title=title, defaultextension=".json",
                                            filetypes=[(_("Szolgáltatások"), "*.json")],
                                            initialfile=f"services-{date.today()}.json")
        if not path:
            return
        try:
            export_file(path, data)
        except OSError as exc:
            self.message(_("Nem sikerült: {error}").format(error=exc), error=True)
            return
        self.message(_("Kész: {n} szolgáltatás.").format(n=len(data)) + f" {path}")

    def load_file(self):
        title = _("Szolgáltatások") + " – " + _("Import…")
        path = filedialog.askopenfilename(parent=self.top, title=title, filetypes=[(_("Szolgáltatások"), "*.json")])
        if not path or not messagebox.askyesno(
                title, _("Csak saját, megbízható fájlt válassz. A benne lévő kulcsok és címek felülírják "
                         "az itt megadottakat. Folytatod?"), default="no", parent=self.top):
            return
        try:
            new = import_file(path)
            save(self.root, merge(load(self.root), new))
        except (OSError, ValueError) as exc:
            self.message(_("Nem sikerült: {error}").format(error=exc), error=True)
            return
        self.build()
        self.on_saved()
        self.message(_("Kész: {n} szolgáltatás.").format(n=len(new)))
