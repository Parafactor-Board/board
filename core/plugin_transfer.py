"""Portable, data-only archives for companions. Never unpack into a live plugin.

A plugin lists its own portable files in plugin.json ("transfer", see plugins.py); they live under
userdata/<id>/. The three games below predate that and need database and speech handling of their own.
"""

import json
import math
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import time
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

from PIL import Image

from i18n import _


JIME = "jime"
GODS = "sleeping-gods"
HOGWARTS = "hogwarts-battle"
SUPPORTED = (JIME, GODS, HOGWARTS)
FORMAT = "ParaFactor Board / 1"
MANIFEST = "board.json"
DATABASE = {GODS: "stories.sqlite3", JIME: "data/jime.db"}
SPEECH = {GODS: "speech.json", JIME: "narrator/settings.json"}
SETTINGS = {
    GODS: {"settings.json", "speech.json", "game_mode.txt", "world.jpg"},
    JIME: {"narrator/settings.json", "jime3d/settings.json", "jime3d/calibration.json"},
    HOGWARTS: {"location.json", "display.json", "table.json", "cards.json", "playlists.json"},
}
FOLDERS = {
    GODS: ("maps", "voices"),
    JIME: ("data", "narrator/egyeni", "voices", "samples", "tts-server/voices", "jime3d/impostors", "jime3d/thirdparty"),
    HOGWARTS: ("backgrounds",),
}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
ART = IMAGES | {".json", ".glb", ".gltf", ".bin", ".obj", ".mtl", ".hdr", ".exr", ".npy"}
JIME_ART = ("data/map", "data/tokens", "data/3d/battle", "data/tiles/ai", "data/tiles/material",
            "data/tiles/masks_auto", "data/tiles/relief", "jime3d/impostors", "jime3d/thirdparty")
SECRETS = {"key", "api_key", "apikey", "token", "password", "secret", "authorization"}


@dataclass
class Result:
    count: int
    missing: int
    backup: Path | None = None


def _rules(plugin):
    """The plugin's own file list. The built-in games keep their special handling."""
    return None if plugin.id in SUPPORTED else plugin.transfer


def supported(plugin):
    """Whether the card gets Export… and Import…. userdata/backups/ is ours, not a game's data folder."""
    return plugin.id in SUPPORTED or bool(
        plugin.transfer and re.fullmatch(r"[\w-]+", plugin.id, re.ASCII) and plugin.id != "backups")


def _base(plugin, root):
    if not supported(plugin):
        raise ValueError(plugin.id)
    return plugin.path if plugin.id == JIME else root / "userdata" / plugin.id


def _match(pattern, name):
    """* ? [] never cross a folder, and letter case matters, as it does inside the archive."""
    parts, wanted = name.split("/"), pattern.split("/")
    return len(parts) == len(wanted) and all(fnmatchcase(part, want) for part, want in zip(parts, wanted))


def _allowed(game, name, rules=None):
    """Only data paths we know how to create. Also reject Windows device names and aliases."""
    if not isinstance(name, str) or re.search(r'[\\:<>"|?*\x00-\x1f]', name):
        return False
    if any(not part or part.endswith((".", " ")) or PureWindowsPath(part).is_reserved()
           for part in name.split("/")):
        return False
    if rules is not None:
        return name.casefold() != MANIFEST and any(_match(pattern, name) for pattern in rules.files)
    if name in SETTINGS[game] or name == DATABASE.get(game):
        return True
    if game == HOGWARTS:
        return bool(re.fullmatch(r"backgrounds/(?:film/[1-7]-[1-4]|stills/[1-7]-[1-4]/[0-9a-f]{64})\.png", name))
    ext = Path(name).suffix.lower()
    if name.startswith("voices/"):
        return name.lower().endswith((".onnx", ".onnx.json"))
    if game == GODS:
        return name.startswith(("maps/", "sources/")) and (ext in IMAGES | {".pdf"} or name.endswith("/scene.json"))
    return (any(name.startswith(folder + "/") for folder in JIME_ART) and ext in ART
            or name.startswith(("samples/", "tts-server/voices/")) and ext in {".wav", ".mp3", ".flac", ".ogg"}
            or name.startswith("narrator/egyeni/") and ext in {".json", ".txt"}
            or name == "data/models/depth_anything_v2_small.onnx"
            or bool(re.fullmatch(r"data/(tiles/Tile\w+\.png|3d/layout[\w-]*\.json)", name)))


def _link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _files(folder):
    if not folder.is_dir() or _link(folder):
        return
    for parent, dirs, files in os.walk(folder, onerror=_raise):
        dirs[:] = [d for d in dirs if not _link(Path(parent, d))]
        for name in files:
            path = Path(parent, name)
            if path.is_file() and not _link(path):
                yield path


def _raise(error):
    raise error


def _inventory(game, base, rules=None):
    if rules is not None:
        paths = [path for pattern in rules.files for path in base.glob(pattern)]
    else:
        paths = [base / name for name in SETTINGS[game]]
        if game in DATABASE:
            paths.append(base / DATABASE[game])
        for folder in FOLDERS[game]:
            paths.extend(_files(base / folder))
    files = {}
    resolved = base.resolve()
    for path in paths:
        name = path.relative_to(base).as_posix()
        legacy = game == HOGWARTS and re.fullmatch(r"backgrounds/[1-7]-[1-4]\.png", name)
        if not legacy and not _allowed(game, name, rules):
            continue
        if not path.is_file() or _link(path) or not path.resolve().is_relative_to(resolved):
            continue
        if legacy:
            # Old imports still work locally. Never resurrect the retired scenery downloads.
            name = "backgrounds/film/" + path.name
            if (base / name).exists():
                continue
            try:
                with Image.open(path, formats=("PNG",)) as image:
                    info = json.loads(image.info.get("credit", "{}"))
                if not isinstance(info, dict) or info.get("local") is not True:
                    continue
            except (OSError, TypeError, ValueError, Image.DecompressionBombError):
                continue
        files[name] = path
    return files


def _json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(path.name)
    return data


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _settings(data, local=None):
    """Do not transfer keys, or attach a destination key to a different speech server."""
    if isinstance(data, list):
        return [_settings(item) for item in data]
    if not isinstance(data, dict):
        return data
    local = local if isinstance(local, dict) else {}
    url = urlsplit(data.get("url") or "")
    if url.username is not None or url.password is not None or url.query or url.fragment:
        raise ValueError(_("A hangszerver címe nem tartalmazhat belépési adatokat vagy paramétereket."))
    clean = {k: _settings(v, local.get(k)) for k, v in data.items() if k.lower() not in SECRETS}
    if data.get("url") == local.get("url"):
        clean.update((k, v) for k, v in local.items() if k.lower() in SECRETS)
    return clean


def _snapshot(source, dest):
    """Include committed WAL changes without copying a live journal or editing the original."""
    deadline = time.monotonic() + 10

    def check_lock(status, remaining, total):
        if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and time.monotonic() > deadline:
            raise sqlite3.OperationalError(_("Előbb zárd be a játékot és a hozzá tartozó ablakokat."))

    dest.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(dest)) as db:
        src.backup(db, progress=check_lock)
        db.execute("PRAGMA journal_mode=DELETE")


def _database(game, path, relocate):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"pages", "stories"} if game == GODS else {"events", "messages"}
        if (not required <= tables or db.execute("PRAGMA quick_check").fetchone() != ("ok",)
                or db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger'").fetchone()):
            raise ValueError(_("Érvénytelen adatbázis."))
        if game == GODS:
            for table, column in (("pages", "source"), ("locations", "map")):
                if table not in tables:
                    continue
                for old, in db.execute(f"SELECT DISTINCT {column} FROM {table}").fetchall():
                    if old:
                        db.execute(f"UPDATE {table} SET {column}=? WHERE {column}=?", (relocate(old), old))


def _check_hogwarts(name, path):
    """Only accept the plugin's own PNGs and portable settings, never executable plugin code."""
    if name.endswith(".png"):
        with Image.open(path, formats=("PNG",)) as image:
            credit = json.loads(image.info.get("credit", "{}"))
            if (image.size != (1920, 1440) or not isinstance(credit, dict)
                    or not isinstance(credit.get("title"), str)):
                raise ValueError(name)
            image.verify()
        return

    def number(value):
        return type(value) in (int, float) and math.isfinite(value)

    data = json.loads(path.read_text(encoding="utf-8"))
    if name == "location.json":
        valid = type(data) is int and 0 <= data < 21
    elif name == "cards.json":
        valid = isinstance(data, list) and len(data) == 3 and all(
            isinstance(pair, list) and len(pair) == 2 and all(number(n) for n in pair) for pair in data)
    elif name == "playlists.json":
        # Stored links are canonical playlist URLs, with no credentials or sharing parameters.
        valid = isinstance(data, list) and all(
            isinstance(row, dict) and set(row) == {"name", "url"}
            and isinstance(row["name"], str) and isinstance(row["url"], str)
            and re.fullmatch(r"https://(?:www\.youtube\.com/playlist\?list=[\w-]{2,128}|"
                             r"open\.spotify\.com/playlist/[a-zA-Z0-9]{22})", row["url"], re.ASCII)
            for row in data)
    else:
        valid = (isinstance(data, dict) and set(data) - {"rotation"} == {"zoom", "x", "y"}
                 and all(number(n) for n in data.values())
                 and type(data.get("rotation", 0)) is int and data.get("rotation", 0) in (0, 90, 180, 270))
    if not valid:
        raise ValueError(name)


def _prepare_declared(rules, base, files, stage, importing):
    """A broken picture must not reach a game that opens it at startup. Settings travel without secrets."""
    for name, path in files.items():
        if path.suffix.lower() in IMAGES:
            try:
                with Image.open(path) as image:
                    image.verify()
            except Exception as exc:   # Pillow raises SyntaxError and others besides OSError
                raise ValueError(name) from exc
    for name in rules.settings:
        if name in files:
            local = _json(base / name) if importing and (base / name).is_file() else {}
            data = _settings(_json(files[name]), local)
            files[name] = stage / name
            _save(files[name], data)
    return 0


def _prepare(game, base, files, stage, *, importing, plugin):
    """Rewrite references in temporary copies only. Archive paths are relative to the game's data root."""
    rules = _rules(plugin)
    if rules is not None:
        return _prepare_declared(rules, base, files, stage, importing)
    if game == HOGWARTS:
        for name, path in files.items():
            _check_hogwarts(name, path)
        return 0

    missing = set()
    external = {}

    def relocate(value):
        if importing:
            if not _allowed(GODS, value) or not value.startswith(("maps/", "sources/")):
                raise ValueError(_("Érvénytelen fájlhivatkozás."))
            return str(base / value)
        path = Path(value)
        if not path.is_absolute():
            path = base / path
        if path in external:
            return external[path]
        if path.is_relative_to(base / "maps"):
            name = path.relative_to(base).as_posix()
        else:
            name = f"sources/{len(external)}/{path.name}"
            external[path] = name
        if not _allowed(GODS, name):
            raise ValueError(_("Érvénytelen fájlhivatkozás."))
        if path.is_file() and not _link(path):
            files[name] = path
            if name.startswith("sources/") and path.suffix.lower() in IMAGES:
                layers = path.with_suffix("")
                if (layers / "scene.json").is_file() and (layers / "terrain.jpg").is_file():
                    for layer in _files(layers):
                        key = (Path(name).with_suffix("") / layer.relative_to(layers)).as_posix()
                        if _allowed(GODS, key):
                            files[key] = layer
        else:
            missing.add(name)
        return name

    db = DATABASE[game]
    if db in files:
        if not importing:
            _snapshot(files[db], stage / db)
            files[db] = stage / db
        _database(game, files[db], relocate)
    if game == GODS and "settings.json" in files:
        data = _json(files["settings.json"])
        data["pages"] = [relocate(p) for p in data["pages"]]
        files["settings.json"] = stage / "settings.json"
        _save(files["settings.json"], data)
    if game == JIME and "jime3d/settings.json" in files:
        # The 3D viewer writes to calibration_file. Always use the installed plugin's data paths.
        name = "jime3d/settings.json"
        data = _json(files[name])
        data.update(data_dir="../data", layout_file="../data/3d/layout.json", calibration_file="calibration.json")
        files[name] = stage / name
        _save(files[name], data)

    speech = SPEECH[game]
    if speech in files:
        local = _json(base / speech) if importing and (base / speech).is_file() else {}
        data = _settings(_json(files[speech]), local)
        if game == JIME:
            data.pop("events_dir", None)
            if "events_dir" in local:
                data["events_dir"] = local["events_dir"]
            for backend, cfg in local.get("tts", {}).items():
                data.setdefault("tts", {}).setdefault(backend, cfg)
        profiles = data.get("profiles" if game == GODS else "tts", {})
        piper = profiles.get("piper")
        if piper is not None:
            if importing:
                piper["models_dir"] = str(base / "voices") if any(n.startswith("voices/") for n in files) else ""
            else:
                custom = piper.get("models_dir")
                folders = [Path(custom)] if custom else [plugin.path / "voices"]
                if not custom and game == GODS:
                    folders.append(plugin.path.parent / JIME / "voices")
                for folder in folders:
                    for model in folder.glob("*.onnx"):
                        pair = model.with_suffix(".onnx.json")
                        if model.is_file() and pair.is_file() and not _link(model) and not _link(pair):
                            files["voices/" + model.name] = model
                            files["voices/" + pair.name] = pair
                piper["models_dir"] = ""
        files[speech] = stage / speech
        _save(files[speech], data)
    return len(missing)


def export_data(plugin, root, destination, progress=lambda fraction: None):
    game, rules = plugin.id, _rules(plugin)
    base = _base(plugin, root)
    destination = Path(destination)
    if destination.suffix.lower() != ".zip":
        raise ValueError(_("Válassz .zip fájlt."))
    files = _inventory(game, base, rules)
    if not files:
        raise ValueError(_("Még nincs exportálható adat."))
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp)
        missing = _prepare(game, base, files, stage, importing=False, plugin=plugin)
        sizes = {name: path.stat().st_size for name, path in files.items()}
        total, done = sum(sizes.values()), 0
        archive = stage / "data.zip"
        with zipfile.ZipFile(archive, "w", allowZip64=True) as z:
            for name, path in files.items():
                if not _allowed(game, name, rules):
                    raise ValueError(name)
                method = zipfile.ZIP_STORED if path.suffix.lower() in IMAGES else zipfile.ZIP_DEFLATED
                z.write(path, name, compress_type=method, compresslevel=1)
                if z.getinfo(name).file_size != sizes[name]:
                    raise ValueError(_("Exportálás közben módosult egy fájl."))
                done += sizes[name]
                progress(done / max(1, total))
            z.writestr(MANIFEST, json.dumps(dict(format=FORMAT, plugin=game, files=sizes, missing=missing)))
        archive.replace(destination)
    return Result(len(files), missing)


def _unpack(game, archive, stage, progress, rules=None):
    invalid = _("Sérült vagy ismeretlen adatcsomag.")
    with zipfile.ZipFile(archive) as z:
        if MANIFEST not in z.namelist() or z.getinfo(MANIFEST).file_size > 8 * 1024 * 1024:
            raise ValueError(invalid)
        meta = json.loads(z.read(MANIFEST))
        if not isinstance(meta, dict) or meta.get("format") != FORMAT:
            raise ValueError(invalid)
        if meta.get("plugin") != game:
            raise ValueError(_("Ez a csomag másik játékhoz tartozik."))
        sizes = meta.get("files")
        missing = meta.get("missing", 0)
        if (not isinstance(sizes, dict) or not sizes or type(missing) is not int or missing < 0
                or len(sizes) + 1 != len(z.infolist()) or len({n.casefold() for n in sizes}) != len(sizes)):
            raise ValueError(invalid)
        for name, size in sizes.items():
            if not _allowed(game, name, rules):
                raise ValueError(invalid)
            try:
                entry = z.getinfo(name)
            except KeyError:
                raise ValueError(invalid) from None
            if (type(size) is not int or entry.file_size != size or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.orig_filename != name):
                raise ValueError(invalid)
        total, done = sum(sizes.values()), 0
        if total > shutil.disk_usage(stage).free:
            raise OSError(_("Nincs elég szabad hely az importáláshoz."))
        files = {}
        for name, size in sizes.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
            if path.stat().st_size != size:
                raise ValueError(invalid)
            files[name] = path
            done += size
            progress(done / max(1, total))
        return files, missing


def _publish(base, game, files, backups):
    """Keep conflicting local files together, including SQLite sidecars. Undo a partial publication."""
    names = list(files)
    db = DATABASE.get(game)
    if db in files:
        names.extend(db + ext for ext in ("-wal", "-shm", "-journal"))
    resolved = base.resolve()
    for name in names:
        target = base / name
        if (target.resolve() != resolved / name or _link(target)
                or (target.exists() and not target.is_file())):
            raise ValueError(_("Érvénytelen célmappa."))
    backup = None
    saved, installed = [], []
    try:
        for name in names:
            target = base / name
            if target.exists():
                if backup is None:
                    backups.mkdir(parents=True, exist_ok=True)
                    prefix = f"{game}-{datetime.now():%Y%m%d-%H%M%S}-"
                    backup = Path(tempfile.mkdtemp(prefix=prefix, dir=backups))
                (backup / name).parent.mkdir(parents=True, exist_ok=True)
                target.rename(backup / name)
                saved.append(name)
        for name, source in files.items():
            target = base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            source.rename(target)
            installed.append(target)
    except OSError:
        for target in reversed(installed):
            target.unlink()
        for name in reversed(saved):
            (backup / name).rename(base / name)
        raise
    return backup


def import_data(plugin, root, archive, progress=lambda fraction: None):
    base = _base(plugin, root)
    userdata = root / "userdata"
    userdata.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=userdata) as tmp:
        stage = Path(tmp)
        try:
            files, missing = _unpack(plugin.id, archive, stage, progress, _rules(plugin))
        except (zipfile.BadZipFile, json.JSONDecodeError) as exc:
            raise ValueError(_("Sérült vagy ismeretlen adatcsomag.")) from exc
        _prepare(plugin.id, base, files, stage, importing=True, plugin=plugin)
        backup = _publish(base, plugin.id, files, userdata / "backups")
    return Result(len(files), missing, backup)
