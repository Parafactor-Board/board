"""A plugin's Python packages: plugins/<id>/requirements.txt is installed into the shared .venv before an action
runs, whenever it differs from the copy saved at the last install (.venv/plugin-<id>-requirements.txt),
or when a listed package is not actually installed (the stamp can outlive a wiped site-packages).
plugins.launch() starts the action through this script only then, in the action's own console:

    python core/plugin_env.py <root> <plugin folder> <plugin id> -- <action command...>
"""

import importlib.metadata
import os
import re
import subprocess
import sys
from pathlib import Path

import i18n

REQUIREMENTS = "requirements.txt"


def stamp_file(root, plugin_id):
    return Path(root) / ".venv" / f"plugin-{plugin_id}-requirements.txt"


def requirement_names(text):
    names = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = re.split(r"[\s<>=!~;\[]", line, maxsplit=1)[0]
        if name:
            names.append(name)
    return names


def packages_missing(text):
    """Distribution names from a requirements.txt that this interpreter does not have installed."""
    missing = []
    for name in requirement_names(text):
        try:
            importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
    return missing


def needs_install(plugin_dir, plugin_id, root):
    req = Path(plugin_dir) / REQUIREMENTS
    if not req.is_file():
        return False
    stamp = stamp_file(root, plugin_id)
    try:
        same = stamp.read_bytes() == req.read_bytes()
    except OSError:
        same = False
    if not same:
        return True
    return bool(packages_missing(req.read_text(encoding="utf-8")))


def apply_language():
    """The launcher passes its language as KERET_LANG; this process does not share the launcher's i18n state."""
    i18n.set_language(os.environ.get("KERET_LANG", ""))


def install(plugin_dir, plugin_id, root, python=sys.executable):
    req = Path(plugin_dir) / REQUIREMENTS
    print(i18n._("== {id}: Python-csomagok telepítése ({req})").format(id=plugin_id, req=req), flush=True)
    code = subprocess.call([python, "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req)])
    if code == 0:
        stamp = stamp_file(root, plugin_id)
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_bytes(req.read_bytes())
    return code


def main(argv):
    if "--" not in argv or argv.index("--") != 4:
        print(__doc__)
        return 2
    root, plugin_dir, plugin_id = argv[1:4]
    apply_language()
    if install(plugin_dir, plugin_id, root) != 0:
        print("\n" + i18n._("A csomagok telepítése nem sikerült (van internetkapcsolat?)."))
        input(i18n._("Enter: bezárás") + " ")
        return 1
    return subprocess.call(argv[5:])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
