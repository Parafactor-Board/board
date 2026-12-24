import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PIL import Image, PngImagePlugin

import plugin_transfer as transfer
from plugins import Plugin, Transfer


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
    return path


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.other = self.root / "másik gép"
        self.zip = self.root / "adatok.zip"

    def games(self, game):
        return (Plugin(game, root / "plugins" / game) for root in (self.root, self.other))

    def test_plugin_declared_files_need_no_framework_support(self):
        rules = Transfer(("settings.json", "*.json", "deck/[0-9][0-9].txt", "rajz/kávézó.png"), ("settings.json",))
        src, dst = (Plugin("uj-jatek", root / "plugins" / "uj-jatek", transfer=rules)
                    for root in (self.root, self.other))
        self.assertTrue(transfer.supported(src))
        self.assertFalse(transfer.supported(Plugin("uj-jatek", src.path)))
        self.assertFalse(transfer.supported(Plugin("backups", src.path, transfer=rules)))
        self.assertFalse(transfer.supported(Plugin("../kint", src.path, transfer=rules)))
        data = self.root / "userdata" / src.id
        imported = self.other / "userdata" / dst.id
        put(data / "settings.json", {"voice": True, "speech": {"url": "http://example.org", "key": "hidden"}})
        put(data / "save.json", {"week": 3})
        put(data / "deck/01.txt", "kérdés|válasz")
        (data / "rajz").mkdir()
        Image.new("RGB", (8, 8), "navy").save(data / "rajz/kávézó.png")
        for name in ("deck/jegyzet.txt", "deck/001.txt", "deck/02.txt/x.txt", "scans/01.png", "rajz/más.png",
                     "rajz/alsó/kávézó.png", "board.json", "companion.py"):
            put(data / name, "excluded")
        put(imported / "deck/01.txt", "old")
        put(imported / "scans/01.png", "keep")
        put(imported / "settings.json", {"speech": {"url": "http://example.org", "key": "local"}})
        expected = {"settings.json", "save.json", "deck/01.txt", "rajz/kávézó.png"}
        result = transfer.export_data(src, self.root, self.zip)
        self.assertEqual((result.count, result.missing), (len(expected), 0))
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(set(z.namelist()), expected | {"board.json"})
            self.assertNotIn(b"hidden", z.read("settings.json"))
        result = transfer.import_data(dst, self.other, self.zip)
        self.assertEqual((result.backup / "deck/01.txt").read_text(), "old")
        self.assertEqual((imported / "deck/01.txt").read_text(encoding="utf-8"), "kérdés|válasz")
        self.assertEqual((imported / "scans/01.png").read_text(), "keep")
        self.assertEqual((imported / "rajz/kávézó.png").read_bytes(), (data / "rajz/kávézó.png").read_bytes())
        self.assertEqual(transfer._json(imported / "save.json"), {"week": 3})
        self.assertEqual(transfer._json(imported / "settings.json"),
                         {"voice": True, "speech": {"url": "http://example.org", "key": "local"}})
        self.assertEqual(transfer.export_data(dst, self.other, self.zip).count, len(expected))

    def test_plugin_declared_archive_cannot_add_other_files(self):
        dst = Plugin("uj-jatek", self.other / "plugins" / "uj-jatek",
                     transfer=Transfer(("deck/[0-9][0-9].txt", "rajz/*.png")))
        original = put(self.other / "userdata" / dst.id / "deck/01.txt", "old")
        for name, value in (("deck/companion.py", b"code"), ("deck/mely/02.txt", b"deep"), ("../02.txt", b"out"),
                            ("Deck/02.txt", b"case"), ("rajz/a.png", b"broken"), ("settings.json", b"{}")):
            with self.subTest(name=name):
                with zipfile.ZipFile(self.zip, "w") as z:
                    files = {"deck/01.txt": 3, name: len(value)}
                    z.writestr("board.json", json.dumps(dict(format=transfer.FORMAT, plugin=dst.id, files=files)))
                    z.writestr("deck/01.txt", b"new")
                    z.writestr(name, value)
                with self.assertRaises(ValueError):
                    transfer.import_data(dst, self.other, self.zip)
                self.assertEqual(original.read_text(), "old")

    def test_hogwarts_gallery_settings_and_backup(self):
        src, dst = self.games("hogwarts-battle")
        data = self.root / "userdata" / src.id
        imported = self.other / "userdata" / dst.id
        settings = {"location.json": 20, "cards.json": [[96, 72], [75, 75], [63.5, 88]],
                    "display.json": {"zoom": 90, "x": 0.1, "y": 0.2},
                    "table.json": {"zoom": 110, "x": 0.4, "y": 0.3, "rotation": 270},
                    "playlists.json": [{"name": "Zene", "url": "https://www.youtube.com/playlist?list=PL123"}]}
        for name, value in settings.items():
            put(data / name, value)
        active = "backgrounds/film/7-4.png"
        still = "backgrounds/stills/7-4/" + "a"*64 + ".png"
        image = Image.new("RGB", (1920, 1440), "navy")
        meta = PngImagePlugin.PngInfo()
        meta.add_itxt("credit", json.dumps({"title": "saját.png", "local": True}))
        for name in (active, still, "backgrounds/2-1.png", "backgrounds/7-4.png"):
            (data / name).parent.mkdir(parents=True, exist_ok=True)
            image.save(data / name, pnginfo=meta)
        image.save(data / "backgrounds/1-1.png")
        for name in ("clip/tokenizer.json", "clip/onnx/model.onnx", "voices/model.onnx",
                     "backups/old/location.json", "backgrounds/film/temp/1-2.png",
                     "backgrounds/stills/1-1/other.png", "backgrounds/film/script.py", "config.json"):
            put(data / name, "excluded")
        put(imported / active, "old")
        put(imported / "clip/tokenizer.json", "keep")
        put(imported / "location.json", 1)
        result = transfer.export_data(src, self.root, self.zip)
        expected = set(settings) | {active, still, "backgrounds/film/2-1.png"}
        self.assertEqual((result.count, result.missing), (len(expected), 0))
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(set(z.namelist()), expected | {"board.json"})
        result = transfer.import_data(dst, self.other, self.zip)
        self.assertEqual((result.backup / active).read_text(), "old")
        self.assertEqual((result.backup / "location.json").read_text(), "1")
        self.assertEqual((imported / "clip/tokenizer.json").read_text(), "keep")
        for name in set(settings) | {active, still}:
            self.assertEqual((imported / name).read_bytes(), (data / name).read_bytes())
        self.assertEqual((imported / "backgrounds/film/2-1.png").read_bytes(),
                         (data / "backgrounds/2-1.png").read_bytes())
        self.assertEqual(transfer.export_data(dst, self.other, self.zip).count, len(expected))

    def test_hogwarts_invalid_archive_leaves_local_settings_intact(self):
        _, dst = self.games("hogwarts-battle")
        original = put(self.other / "userdata" / dst.id / "location.json", 7)
        for name, value in (("clip/model.onnx", b"private"), ("backgrounds/film/2-3.png", b"broken"),
                            ("playlists.json", b"{}"), ("cards.json", b"[]"), ("table.json", b"null"),
                            ("table.json", b'{"zoom":100,"x":0,"y":0,"rotation":45}')):
            with self.subTest(name=name):
                with zipfile.ZipFile(self.zip, "w") as z:
                    files = {"location.json": 1, name: len(value)}
                    z.writestr("board.json", json.dumps(dict(format=transfer.FORMAT, plugin=dst.id, files=files)))
                    z.writestr("location.json", b"0")
                    z.writestr(name, value)
                with self.assertRaises((ValueError, OSError)):
                    transfer.import_data(dst, self.other, self.zip)
                self.assertEqual(original.read_text(), "7")

    def test_book_scans_pins_selections_and_layers_survive_two_moves(self):
        src, dst = self.games("sleeping-gods")
        data = self.root / "userdata" / src.id
        image = put(data / "maps/02.jpg", "map")
        put(data / "maps/02/scene.json", {})
        put(data / "maps/02/terrain.jpg", "layer")
        custom = put(self.root / "saját/02.jpg", "custom")
        put(self.root / "saját/02/scene.json", {})
        put(self.root / "saját/02/terrain.jpg", "custom layer")
        put(data / "settings.json", dict(pages=[str(image), str(custom)], ship=[1, .2, .7], index=1, rotation=90))
        put(data / "game_mode.txt", "brutal")
        put(data / "speech.json", {"engine": "windows", "auto_read": True, "profiles": {}})
        scan = put(self.root / "külső/szöveg.pdf", "original")
        with closing(sqlite3.connect(data / "stories.sqlite3")) as db, db:
            db.executescript("""
                CREATE TABLE pages(source, sheet);
                CREATE TABLE stories(body);
                CREATE TABLE locations(map, id);
                CREATE TABLE page_marks(color);
                INSERT INTO page_marks VALUES('mint');
                INSERT INTO stories VALUES('Javított szöveg');
            """)
            db.executemany("INSERT INTO pages VALUES(?,?)", [(str(scan), 1), (str(scan), 2)])
            db.executemany("INSERT INTO locations VALUES(?,?)", [(str(image), 1), (str(custom), 2)])
        result = transfer.export_data(src, self.root, self.zip)
        self.assertEqual(result.missing, 0)
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(sum(name.endswith(".pdf") for name in z.namelist()), 1)
        scan.unlink()
        custom.unlink()
        transfer.import_data(dst, self.other, self.zip)
        imported = self.other / "userdata" / dst.id
        settings = transfer._json(imported / "settings.json")
        self.assertEqual(settings["ship"], [1, .2, .7])
        pages = list(map(Path, settings["pages"]))
        self.assertTrue(all(path.is_relative_to(imported) for path in pages))
        self.assertEqual([page.read_text() for page in pages], ["map", "custom"])
        self.assertEqual((pages[1].with_suffix("") / "terrain.jpg").read_text(), "custom layer")
        with closing(sqlite3.connect(imported / "stories.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT * FROM page_marks").fetchone(), ("mint",))
            self.assertEqual(db.execute("SELECT * FROM stories").fetchone(), ("Javított szöveg",))
            self.assertEqual([Path(row[0]) for row in db.execute("SELECT map FROM locations ORDER BY id")], pages)
            self.assertEqual(Path(db.execute("SELECT source FROM pages").fetchone()[0]).read_text(), "original")
        self.assertEqual(transfer.export_data(dst, self.other, self.zip).missing, 0)

    def test_jime_wal_local_secrets_and_conflict_backup(self):
        src, dst = self.games("jime")
        put(src.path / "data/tiles/Tile123A.png", "new")
        put(src.path / "data/3d/battle/town.glb", "3D")
        put(src.path / "narrator/egyeni/hu/kiejtes.json", {"ő": "ő"})
        put(src.path / "narrator/settings.json", dict(url="http://example.org", key="hidden1", speed=1.1,
                                                     tts={"openai": {"key": "hidden2", "model": "tts"}}))
        for name in ("plugin.json", "narrator/gui.py", "data/tiles/fit.json", "data/map/unwanted.exe",
                     "narrator/sablon/hu/kiejtes.json", "tts-server/.env"):
            put(src.path / name, "private")
        put(dst.path / "data/tiles/Tile123A.png", "old")
        put(dst.path / "narrator/settings.json", dict(url="http://localhost", key="local",
                                                     tts={"openai": {"key": "keep"}}))
        with closing(sqlite3.connect(src.path / "data/jime.db")) as db:
            db.executescript("PRAGMA journal_mode=WAL; CREATE TABLE events(id); CREATE TABLE messages(text);"
                             "INSERT INTO messages VALUES('utolsó');")
            transfer.export_data(src, self.root, self.zip)
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(set(z.namelist()), {"board.json", "narrator/settings.json", "data/jime.db",
                                                 "data/tiles/Tile123A.png", "data/3d/battle/town.glb",
                                                 "narrator/egyeni/hu/kiejtes.json"})
            self.assertNotIn(b"hidden", z.read("narrator/settings.json"))
        result = transfer.import_data(dst, self.other, self.zip)
        cfg = transfer._json(dst.path / "narrator/settings.json")
        self.assertEqual(cfg["speed"], 1.1)
        self.assertNotIn("key", cfg)
        self.assertEqual(cfg["tts"]["openai"]["key"], "keep")
        self.assertEqual((result.backup / "data/tiles/Tile123A.png").read_text(), "old")
        self.assertEqual((dst.path / "data/tiles/Tile123A.png").read_text(), "new")
        with closing(sqlite3.connect(dst.path / "data/jime.db")) as db:
            self.assertEqual(db.execute("SELECT * FROM messages").fetchone(), ("utolsó",))

    def test_wrong_game_and_invalid_files_do_not_touch_data(self):
        src, dst = self.games("jime")
        put(src.path / "data/map/a.png", "new")
        transfer.export_data(src, self.root, self.zip)
        with self.assertRaises(ValueError):
            transfer.import_data(Plugin("sleeping-gods", self.other), self.other, self.zip)
        original = put(dst.path / "data/map/a.png", "old")
        for bad in ("../outside.png", "data/map/../file.png", "data/map/a.png:other", "data/map/NUL.png",
                    "data/map/script.py", "narrator/gui.py", "data/map/A.png", "data/jime.db"):
            with self.subTest(bad=bad), zipfile.ZipFile(self.zip, "w") as z:
                files = {"data/map/a.png": 3, bad: 3}
                z.writestr("board.json", json.dumps(dict(format=transfer.FORMAT, plugin="jime", files=files)))
                for name in files:
                    z.writestr(name, b"new")
            with self.assertRaises((ValueError, sqlite3.DatabaseError)):
                transfer.import_data(dst, self.other, self.zip)
            self.assertEqual(original.read_text(), "old")

    def test_local_paths_and_piper_model_pair(self):
        src, dst = self.games("jime")
        models = self.root / "modellek"
        put(models / "hu.onnx", "voice")
        put(models / "hu.onnx.json", {})
        put(models / "notes.txt", "unrelated")
        put(src.path / "narrator/settings.json", {"tts": {"piper": {"models_dir": str(models)}}})
        put(src.path / "jime3d/settings.json", {"animate": True, "calibration_file": "old/location.json"})
        transfer.export_data(src, self.root, self.zip)
        transfer.import_data(dst, self.other, self.zip)
        cfg = transfer._json(dst.path / "narrator/settings.json")
        folder = Path(cfg["tts"]["piper"]["models_dir"])
        self.assertEqual(folder, dst.path / "voices")
        self.assertEqual({p.name for p in folder.iterdir()}, {"hu.onnx", "hu.onnx.json"})
        view = transfer._json(dst.path / "jime3d/settings.json")
        self.assertTrue(view["animate"])
        self.assertEqual(view["calibration_file"], "calibration.json")

    def test_missing_scan_report_and_export_failure_keep_existing_zip(self):
        src, dst = self.games("sleeping-gods")
        data = self.root / "userdata" / src.id
        put(data / "settings.json", {"pages": [str(self.root / "absent.jpg")]})
        self.assertEqual(transfer.export_data(src, self.root, self.zip).missing, 1)
        put(data / "settings.json", "{")
        with self.assertRaises(ValueError):
            transfer.export_data(src, self.root, self.zip)
        self.assertEqual(transfer.import_data(dst, self.other, self.zip).missing, 1)

    def test_publish_failure_restores_previous_files(self):
        src, dst = self.games("jime")
        for name in ("data/map/a.png", "data/map/b.png"):
            put(src.path / name, "new")
            put(dst.path / name, "old")
        transfer.export_data(src, self.root, self.zip)
        rename = Path.rename

        def fail_second(path, target):
            if path.name == "b.png" and target.is_relative_to(dst.path) and "backups" not in path.parts:
                raise PermissionError("locked")
            return rename(path, target)

        with patch.object(Path, "rename", fail_second), self.assertRaises(PermissionError):
            transfer.import_data(dst, self.other, self.zip)
        self.assertEqual((dst.path / "data/map/a.png").read_text(), "old")
        self.assertEqual((dst.path / "data/map/b.png").read_text(), "old")
