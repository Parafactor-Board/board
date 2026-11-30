"""Plugin discovery for the framework: every plugins/<id>/plugin.json is one installed game.

A game is installed by copying its folder into plugins/. Folders starting with '.' or '_' are ignored.
A broken manifest does not stop the launcher; the plugin is listed with its errors instead.
name, description and an action's label may be a string or {"hu": ..., "en": ...} (i18n.pick).
"status" (optional): a script that prints {"<action id>": {"state": "ok" | "warn" | "error", "text": "..."}} as JSON;
the launcher shows the text under the action's button (read_status).
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import i18n
from i18n import _

CORE_DIR = Path(__file__).resolve().parent
ROOT = CORE_DIR.parent
PLUGINS_DIR = ROOT / "plugins"
CONFIG_FILE = CORE_DIR / "config.json"
MANIFEST = "plugin.json"
RUNNABLE = {".ps1", ".py", ".cmd", ".bat", ".exe"}
DEFAULT_CONFIG = {"name": "ParaFactor Board", "logo": "assets/logo.png", "language": "hu", "appearance": "dark",
                  "update_repo": "Parafactor-Board/board", "plugin_org": "Parafactor-Board",
                  "plugin_topic": "parafactor-plugin"}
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
class Plugin:
    id: str
    path: Path
    name: str = ""
    description: str = ""
    icon: Path | None = None
    version: str = ""
    repo: str = ""            # GitHub owner/name, the source of updates
    status: Path | None = None   # script reporting the state of the actions
    actions: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    @property
    def default_action(self):
        return next((a for a in self.actions if a.default), self.actions[0] if self.actions else None)


def load_config(path=CONFIG_FILE):
    cfg = dict(DEFAULT_CONFIG)
    try:
        cfg.update(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg


def save_config_value(key, value, path=CONFIG_FILE):
    """Change one key of config.json, keeping the others as written."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data[key] = value
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _inside(folder, rel):
    """rel resolved under folder, or None if it is missing or points outside the plugin folder."""
    p = (folder / rel).resolve()
    if not p.is_relative_to(folder.resolve()) or not p.is_file():
        return None
    return p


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


def _env(root):
    return dict(os.environ, KERET_ROOT=str(Path(root)), KERET_LANG=i18n.language())


def launch(plugin, action, root=ROOT):
    """Start the action in its own console, in the plugin folder; KERET_ROOT points at the shared .venv/.godot-bin,
    KERET_LANG is the launcher's language."""
    flags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
    return subprocess.Popen(command(action, root), cwd=plugin.path, env=_env(root), creationflags=flags)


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
