"""Plugin discovery for the framework: every plugins/<id>/plugin.json is one installed game.

A game is installed by copying its folder into plugins/. Folders starting with '.' or '_' are ignored.
A broken manifest does not stop the launcher; the plugin is listed with its errors instead.
name, description and an action's label may be a string or {"hu": ..., "en": ...} (i18n.pick).
"status" (optional): a script that prints {"<action id>": {"state": "ok" | "warn" | "error", "text": "..."}} as JSON;
the launcher shows the text under the action's button (read_status).
"transfer" (optional): {"files": [...], "settings": [...]}, the data under userdata/<id>/ that Export… and Import…
on the card may move to another computer (plugin_transfer.py), so a new game needs no change in the framework.
"services" (optional): the external services the game uses, [{"id", "name", "fields": [{"id", "label", "default",
"secret"}]}]; the launcher's Services window asks for their keys and addresses once for every game (services.py).
requirements.txt (optional) in the plugin folder: its Python packages, installed into the shared .venv before an
action starts whenever the list changed or a listed package is missing (plugin_env.py).
"""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import i18n
import plugin_env
from i18n import _

CORE_DIR = Path(__file__).resolve().parent
APP_DIR = CORE_DIR.parent      # the program: core/, VERSION, the exe; read-only in Program Files
INSTALLED_MARKER = "installed"  # written by the installer (core/installer/board.iss)
DATA_DIR_NAME = "ParaFactor Board"
APP_CONFIG = CORE_DIR / "config.json"   # the release's settings, the defaults of an installed copy


def data_root(app_dir=APP_DIR, local_appdata=None):
    """Where the writable part lives: the shared .venv and .godot-bin, plugins/ and the user's config.json.
    An installed copy (with the installer's marker file) uses %LOCALAPPDATA%\\ParaFactor Board, a portable or
    developer copy its own folder. Core/indito/Indito.cs decides the same way."""
    local_appdata = local_appdata or os.environ.get("LOCALAPPDATA")
    if (Path(app_dir) / INSTALLED_MARKER).is_file() and local_appdata:
        return Path(local_appdata) / DATA_DIR_NAME
    return Path(app_dir)


ROOT = data_root()
INSTALLED = ROOT != APP_DIR
PLUGINS_DIR = ROOT / "plugins"
CONFIG_FILE = ROOT / "config.json" if INSTALLED else APP_CONFIG
MANIFEST = "plugin.json"
RUNNABLE = {".ps1", ".py", ".cmd", ".bat", ".exe"}
DEFAULT_CONFIG = {"name": "ParaFactor Board", "logo": "assets/logo.png", "language": "hu", "appearance": "dark",
                  "update_repo": "Parafactor-Board/board", "plugin_org": "Parafactor-Board",
                  "plugin_topic": "parafactor-plugin", "check_updates": True}
STATES = ("ok", "warn", "error")
STATUS_TIMEOUT = 30


@dataclass
class Action:
    id: str
    label: str
    run: Path
    args: list = field(default_factory=list)
    default: bool = False


@dataclass
class Transfer:
    files: tuple           # '/'-separated patterns under userdata/<id>/; * ? [] stay within one folder
    settings: tuple = ()   # the JSON files among them that travel without keys and passwords


@dataclass
class Field:
    id: str                # "key", "url", "region", …; "url" must be an http(s) address
    label: str
    default: str = ""      # what the plugin uses while the field is empty
    secret: bool = False   # typed masked, and left out of an export unless asked for


@dataclass
class Service:
    id: str                # plugins naming the same id share one entry, e.g. "openai"
    name: str
    fields: list = field(default_factory=list)


@dataclass
class Plugin:
    id: str
    path: Path
    name: str = ""
    description: str = ""
    icon: Path | None = None
    version: str = ""
    repo: str = ""            # GitHub owner/name, the source of updates
    status: Path | None = None   # script reporting the state of the actions
    transfer: Transfer | None = None   # the data files Export… and Import… may move
    services: list = field(default_factory=list)   # external services whose keys and addresses the launcher keeps
    actions: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    @property
    def default_action(self):
        return next((a for a in self.actions if a.default), self.actions[0] if self.actions else None)


def _read_json_dict(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_config(path=CONFIG_FILE, defaults=APP_CONFIG):
    """DEFAULT_CONFIG, then the release's core/config.json (when the user's file is elsewhere), then the user's."""
    cfg = dict(DEFAULT_CONFIG)
    if defaults is not None and Path(defaults) != Path(path):
        cfg.update(_read_json_dict(defaults))
    cfg.update(_read_json_dict(path))
    return cfg


def save_config_value(key, value, path=CONFIG_FILE):
    """Change one key of config.json, keeping the others as written."""
    path = Path(path)
    data = _read_json_dict(path)
    data[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _inside(folder, rel):
    """rel resolved under folder, or None if it is missing or points outside the plugin folder."""
    p = (folder / rel).resolve()
    if not p.is_relative_to(folder.resolve()) or not p.is_file():
        return None
    return p


def _transfer(raw):
    """The manifest's "transfer" as a Transfer, or None if it could name anything outside userdata/<id>/."""
    if not isinstance(raw, dict):
        return None
    files, settings = raw.get("files"), raw.get("settings", [])
    if not isinstance(files, list) or not files or not isinstance(settings, list):
        return None
    for pattern in files:
        if (not isinstance(pattern, str) or re.search(r'[\\:<>"|\x00-\x1f]', pattern) or "**" in pattern
                or any(part in ("", ".", "..") for part in pattern.split("/"))):
            return None
    if any(name not in files or re.search(r"[*?\[]", name) or not name.lower().endswith(".json")
           for name in settings):
        return None
    return Transfer(tuple(files), tuple(settings))


def _services(raw):
    """The manifest's "services" as [Service], or None if an id could not name an entry of services.json."""
    if not isinstance(raw, list):
        return None
    found = []
    for item in raw:
        fields = item.get("fields") if isinstance(item, dict) else None
        if not isinstance(fields, list) or not fields or not _service_id(item.get("id")):
            return None
        service = Service(item["id"], i18n.pick(item.get("name")) or item["id"])
        for f in fields:
            if (not isinstance(f, dict) or not _service_id(f.get("id")) or not isinstance(f.get("default", ""), str)
                    or type(f.get("secret", False)) is not bool):
                return None
            service.fields.append(Field(f["id"], i18n.pick(f.get("label")) or f["id"], f.get("default", ""),
                                        f.get("secret", False)))
        if len({f.id for f in service.fields}) != len(fields):
            return None
        found.append(service)
    return found if len({s.id for s in found}) == len(found) else None


def _service_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", value) is not None


def load_plugin(folder):
    folder = Path(folder)
    plugin = Plugin(id=folder.name, path=folder, name=folder.name)
    try:
        data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except FileNotFoundError:
        plugin.errors.append(_("nincs {file}").format(file=MANIFEST))
        return plugin
    except (OSError, ValueError) as e:
        plugin.errors.append(_("hibás {file}: {error}").format(file=MANIFEST, error=e))
        return plugin
    if not isinstance(data, dict):
        plugin.errors.append(_("a {file} nem JSON objektum").format(file=MANIFEST))
        return plugin

    plugin.id = str(data.get("id") or folder.name)
    plugin.name = i18n.pick(data.get("name"))
    plugin.description = i18n.pick(data.get("description"))
    plugin.version = str(data.get("version") or "")
    plugin.repo = str(data.get("repo") or "")
    if not plugin.name:
        plugin.name = folder.name
        plugin.errors.append(_("hiányzik a név (name)"))
    if data.get("icon"):
        plugin.icon = _inside(folder, data["icon"])   # a hiányzó ikon nem hiba, csak nincs kép
    if data.get("status"):
        plugin.status = _inside(folder, str(data["status"]))
        if plugin.status is None or plugin.status.suffix.lower() not in RUNNABLE:
            plugin.errors.append(_("állapot: nem futtatható a plugin mappájában: {run}").format(run=data["status"]))
            plugin.status = None
    if "transfer" in data:
        plugin.transfer = _transfer(data["transfer"])
        if plugin.transfer is None:
            plugin.errors.append(_("hibás adatátviteli leírás (transfer)"))
    if "services" in data:
        found = _services(data["services"])
        if found is None:
            plugin.errors.append(_("hibás szolgáltatásleírás (services)"))
        else:
            plugin.services = found

    actions = data.get("actions")
    if not isinstance(actions, list) or not actions:
        plugin.errors.append(_("nincs indítható művelet (actions)"))
        return plugin
    for i, a in enumerate(actions, 1):
        if not isinstance(a, dict) or not a.get("label") or not a.get("run"):
            plugin.errors.append(_("{n}. művelet: kell 'label' és 'run'").format(n=i))
            continue
        label = i18n.pick(a["label"])
        run = _inside(folder, a["run"])
        if run is None:
            plugin.errors.append(_("{label}: nem található a plugin mappájában: {run}").format(label=label, run=a["run"]))
            continue
        if run.suffix.lower() not in RUNNABLE:
            plugin.errors.append(_("{label}: ismeretlen fájltípus: {ext}").format(label=label, ext=run.suffix))
            continue
        args = a.get("args") or []
        if not isinstance(args, list):
            plugin.errors.append(_("{label}: az 'args' lista legyen").format(label=label))
            continue
        plugin.actions.append(Action(id=str(a.get("id") or i), label=label, run=run,
                                     args=[str(x) for x in args], default=bool(a.get("default"))))
    return plugin


def discover(plugins_dir=PLUGINS_DIR):
    plugins_dir = Path(plugins_dir)
    if not plugins_dir.is_dir():
        return []
    found = [load_plugin(d) for d in plugins_dir.iterdir() if d.is_dir() and not d.name.startswith((".", "_"))]
    return sorted(found, key=lambda p: p.name.casefold())


def python_exe(root=ROOT):
    venv = Path(root) / ".venv" / "Scripts" / "python.exe"
    return str(venv) if venv.is_file() else sys.executable


def script_command(script, args=(), root=ROOT):
    run, ext = str(script), Path(script).suffix.lower()
    if ext == ".ps1":
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", run]
    elif ext == ".py":
        cmd = [python_exe(root), run]
    elif ext in (".cmd", ".bat"):
        cmd = ["cmd", "/c", run]
    else:
        cmd = [run]
    return cmd + list(args)


def command(action, root=ROOT):
    return script_command(action.run, action.args, root)


def _env(root, config_file=CONFIG_FILE):
    """KERET_ROOT, KERET_LANG, and KERET_TABLE_SCREEN (JSON, table_screen.py) when a table screen is set."""
    import table_screen   # tkinter / customtkinter, only needed when something is started
    env = dict(os.environ, KERET_ROOT=str(Path(root)), KERET_LANG=i18n.language())
    env.pop("KERET_TABLE_SCREEN", None)
    screen = table_screen.env_value(load_config(config_file).get("table_screen"))
    if screen:
        env["KERET_TABLE_SCREEN"] = screen
    return env


def launch(plugin, action, root=ROOT):
    """Start the action in its own console, in the plugin folder; KERET_ROOT points at the shared .venv/.godot-bin,
    KERET_LANG is the launcher's language, KERET_TABLE_SCREEN the table screen's visible part. A changed or not-yet-installed requirements.txt is installed first,
    in the same console."""
    flags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
    cmd = command(action, root)
    if plugin_env.needs_install(plugin.path, plugin.id, root):
        cmd = [python_exe(root), str(CORE_DIR / "plugin_env.py"), str(root), str(plugin.path), plugin.id, "--"] + cmd
    return subprocess.Popen(cmd, cwd=plugin.path, env=_env(root), creationflags=flags)


def parse_status(text):
    """{action id: (state, text)} from the status script's JSON output; unknown states and other junk are dropped."""
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): (v["state"], str(v.get("text") or "")) for k, v in data.items()
            if isinstance(v, dict) and v.get("state") in STATES}


def read_status(plugin, root=ROOT):
    """Run the plugin's status script without a window; {} if it has none. Errors raise (OSError, TimeoutExpired)."""
    if plugin.status is None:
        return {}
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    env = dict(_env(root), PYTHONIOENCODING="utf-8")
    p = subprocess.run(script_command(plugin.status, root=root), cwd=plugin.path, env=env, creationflags=flags,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=STATUS_TIMEOUT)
    return parse_status(p.stdout)
