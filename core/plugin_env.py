"""A plugin's Python packages: plugins/<id>/requirements.txt is installed into the shared .venv before an action
runs, whenever it differs from the copy saved at the last install (.venv/plugin-<id>-requirements.txt).
plugins.launch() starts the action through this script only then, in the action's own console:

    python core/plugin_env.py <root> <plugin folder> <plugin id> -- <action command...>
"""

import subprocess
import sys
from pathlib import Path

REQUIREMENTS = "requirements.txt"


def stamp_file(root, plugin_id):
    return Path(root) / ".venv" / f"plugin-{plugin_id}-requirements.txt"


def needs_install(plugin_dir, plugin_id, root):
    req = Path(plugin_dir) / REQUIREMENTS
    if not req.is_file():
        return False
    stamp = stamp_file(root, plugin_id)
    try:
        return stamp.read_bytes() != req.read_bytes()
    except OSError:
        return True


def install(plugin_dir, plugin_id, root, python=sys.executable):
    req = Path(plugin_dir) / REQUIREMENTS
    print(f"== {plugin_id}: Python-csomagok telepítése ({req})", flush=True)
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
    if install(plugin_dir, plugin_id, root) != 0:
        print("\nA csomagok telepítése nem sikerült (van internetkapcsolat?).")
        input("Enter: bezárás ")
        return 1
    return subprocess.call(argv[5:])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
