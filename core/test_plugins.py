import json
import tempfile
import unittest
from pathlib import Path

import i18n
import plugins


class PluginsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, name, manifest=None, files=("start.ps1",)):
        folder = self.dir / name
        folder.mkdir()
        for f in files:
            (folder / f).write_text("", encoding="utf-8")
        if manifest is not None:
            text = manifest if isinstance(manifest, str) else json.dumps(manifest)
            (folder / plugins.MANIFEST).write_text(text, encoding="utf-8")
        return folder

    def test_valid_plugin(self):
        self.make("jime", {"name": "Gyűrűk", "icon": "icon.png", "version": "26.11.30001", "repo": "Org/jime", "actions": [
            {"id": "a", "label": "Mesélő", "run": "start.ps1"},
            {"id": "b", "label": "3D", "run": "start3d.ps1", "args": ["-Windowed"], "default": True}]},
            files=("start.ps1", "start3d.ps1", "icon.png"))
        [p] = plugins.discover(self.dir)
        self.assertTrue(p.ok, p.errors)
        self.assertEqual(p.id, "jime")
        self.assertEqual(p.icon.name, "icon.png")
        self.assertEqual([a.label for a in p.actions], ["Mesélő", "3D"])
        self.assertEqual(p.default_action.id, "b")
        self.assertEqual((p.version, p.repo), ("26.11.30001", "Org/jime"))

    def test_default_action_falls_back_to_first(self):
        self.make("x", {"name": "X", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.assertEqual(plugins.discover(self.dir)[0].default_action.label, "A")

    def test_missing_icon_is_not_an_error(self):
        self.make("x", {"name": "X", "icon": "nincs.png", "actions": [{"label": "A", "run": "start.ps1"}]})
        [p] = plugins.discover(self.dir)
        self.assertTrue(p.ok)
        self.assertIsNone(p.icon)

    def test_broken_manifests_are_listed_with_errors(self):
        self.make("nomanifest")
        self.make("badjson", "{nem json")
        self.make("noactions", {"name": "N", "actions": []})
        self.make("missingrun", {"name": "M", "actions": [{"label": "A", "run": "nincs.ps1"}]})
        self.make("badtype", {"name": "T", "actions": [{"label": "A", "run": "readme.txt"}]}, files=("readme.txt",))
        found = {p.path.name: p for p in plugins.discover(self.dir)}
        self.assertEqual(len(found), 5)
        for name, p in found.items():
            self.assertFalse(p.ok, name)
        self.assertIn("plugin.json", found["nomanifest"].errors[0])
        self.assertIn("nincs.ps1", found["missingrun"].errors[0])

    def test_run_outside_plugin_folder_is_rejected(self):
        (self.dir / "kivul.ps1").write_text("", encoding="utf-8")
        self.make("x", {"name": "X", "actions": [{"label": "A", "run": "../kivul.ps1"}]})
        [p] = plugins.discover(self.dir)
        self.assertFalse(p.ok)

    def test_hidden_folders_and_sorting(self):
        self.make("_sablon", {"name": "Sablon", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.make(".rejtett", {"name": "Rejtett", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.make("b", {"name": "catan", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.make("a", {"name": "Gyűrűk", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.assertEqual([p.name for p in plugins.discover(self.dir)], ["catan", "Gyűrűk"])

    def test_missing_plugins_dir(self):
        self.assertEqual(plugins.discover(self.dir / "nincs"), [])

    def test_command_per_file_type(self):
        root = self.dir / "root"
        (root / ".venv" / "Scripts").mkdir(parents=True)
        (root / ".venv" / "Scripts" / "python.exe").write_text("", encoding="utf-8")
        folder = self.dir / "p"
        cases = {"s.ps1": "powershell", "s.py": str(root / ".venv" / "Scripts" / "python.exe"), "s.cmd": "cmd"}
        for name, first in cases.items():
            a = plugins.Action(id="a", label="A", run=folder / name, args=["-X"])
            cmd = plugins.command(a, root)
            self.assertEqual(cmd[0], first)
            self.assertIn(str(folder / name), cmd)
            self.assertEqual(cmd[-1], "-X")
        exe = plugins.Action(id="a", label="A", run=folder / "g.exe")
        self.assertEqual(plugins.command(exe, root), [str(folder / "g.exe")])

    def test_status_script(self):
        self.make("ok", {"name": "O", "status": "status.py", "actions": [{"label": "A", "run": "start.ps1"}]},
                  files=("start.ps1", "status.py"))
        self.make("missing", {"name": "M", "status": "nincs.py", "actions": [{"label": "A", "run": "start.ps1"}]})
        self.make("none", {"name": "N", "actions": [{"label": "A", "run": "start.ps1"}]})
        found = {p.path.name: p for p in plugins.discover(self.dir)}
        self.assertEqual(found["ok"].status.name, "status.py")
        self.assertFalse(found["missing"].ok)
        self.assertIsNone(found["missing"].status)
        self.assertIsNone(found["none"].status)
        self.assertEqual(plugins.read_status(found["none"]), {})

    def test_transfer_declaration(self):
        actions = [{"label": "A", "run": "start.ps1"}]
        files = ["settings.json", "deck/[0-9][0-9].txt", "rajz/kávézó.png"]
        self.make("jo", {"name": "J", "actions": actions, "transfer": {"files": files, "settings": ["settings.json"]}})
        self.make("nincs", {"name": "N", "actions": actions})
        bad = [["a.json"], {"files": []}, {"files": ["../a.json"]}, {"files": ["/a.json"]}, {"files": ["C:/a.json"]},
               {"files": ["a//b.json"]}, {"files": ["**/a.json"]}, {"files": ["a\\b.json"]}, {"files": [1]},
               {"files": ["a.txt"], "settings": ["a.txt"]}, {"files": ["*.json"], "settings": ["*.json"]},
               {"files": ["a.json"], "settings": ["b.json"]}]
        for i, transfer in enumerate(bad):
            self.make(f"rossz{i}", {"name": "R", "actions": actions, "transfer": transfer})
        found = {p.path.name: p for p in plugins.discover(self.dir)}
        self.assertTrue(found["jo"].ok, found["jo"].errors)
        self.assertEqual(found["jo"].transfer, plugins.Transfer(tuple(files), ("settings.json",)))
        self.assertTrue(found["nincs"].ok)
        self.assertIsNone(found["nincs"].transfer)
        for i, transfer in enumerate(bad):
            with self.subTest(transfer=transfer):
                self.assertFalse(found[f"rossz{i}"].ok)
                self.assertIsNone(found[f"rossz{i}"].transfer)

    def test_services_declaration(self):
        actions = [{"label": "A", "run": "start.ps1"}]
        key = {"id": "key", "label": {"hu": "API-kulcs", "en": "API key"}, "secret": True}
        self.make("jo", {"name": "J", "actions": actions, "services": [
            {"id": "openai", "name": "OpenAI", "fields": [key]},
            {"id": "xtts", "fields": [{"id": "url", "default": "http://127.0.0.1:8020"}, key]}]})
        bad = [{"id": "openai"}, [{"id": "openai", "fields": []}], [{"id": "Open AI", "fields": [key]}],
               [{"id": "openai", "fields": [{"id": "../key"}]}], [{"id": "openai", "fields": [key, key]}],
               [{"id": "openai", "fields": [key]}, {"id": "openai", "fields": [key]}],
               [{"id": "openai", "fields": [{"id": "key", "secret": "igen"}]}],
               [{"id": "openai", "fields": [{"id": "url", "default": 8020}]}], ["openai"]]
        for i, declared in enumerate(bad):
            self.make(f"rossz{i}", {"name": "R", "actions": actions, "services": declared})
        found = {p.path.name: p for p in plugins.discover(self.dir)}
        self.assertTrue(found["jo"].ok, found["jo"].errors)
        secret = plugins.Field("key", "API-kulcs", secret=True)
        self.assertEqual(found["jo"].services, [
            plugins.Service("openai", "OpenAI", [secret]),
            plugins.Service("xtts", "xtts", [plugins.Field("url", "url", "http://127.0.0.1:8020"), secret])])
        for i, declared in enumerate(bad):
            with self.subTest(services=declared):
                self.assertFalse(found[f"rossz{i}"].ok)
                self.assertEqual(found[f"rossz{i}"].services, [])

    def test_parse_status(self):
        text = json.dumps({"install": {"state": "ok", "text": "Telepítve: 1.3.0"}, "data": {"state": "warn"},
                           "bad": {"state": "valami", "text": "x"}, "junk": "szöveg"})
        self.assertEqual(plugins.parse_status(text), {"install": ("ok", "Telepítve: 1.3.0"), "data": ("warn", "")})
        self.assertEqual(plugins.parse_status("nem json"), {})
        self.assertEqual(plugins.parse_status("[1, 2]"), {})

    def test_read_status_runs_the_script(self):
        folder = self.make("x", {"name": "X", "status": "status.py", "actions": [{"label": "A", "run": "start.ps1"}]},
                           files=("start.ps1",))
        (folder / "status.py").write_text(
            'import json, os\nprint(json.dumps({"a": {"state": "ok", "text": "kész " + os.environ["KERET_LANG"]}}))\n',
            encoding="utf-8")
        [p] = plugins.discover(self.dir)
        self.assertEqual(plugins.read_status(p), {"a": ("ok", "kész " + i18n.language())})

    def test_config_defaults(self):
        self.assertEqual(plugins.load_config(self.dir / "nincs.json", None)["name"], plugins.DEFAULT_CONFIG["name"])
        cfg = self.dir / "config.json"
        cfg.write_text(json.dumps({"name": "Teszt"}), encoding="utf-8")
        self.assertEqual(plugins.load_config(cfg, None), {**plugins.DEFAULT_CONFIG, "name": "Teszt"})
        self.assertEqual(plugins.load_config(cfg, cfg), {**plugins.DEFAULT_CONFIG, "name": "Teszt"})

    def test_installed_config_is_layered_over_the_release_config(self):
        release = self.dir / "app" / "config.json"
        release.parent.mkdir()
        release.write_text(json.dumps({"name": "Kiadás", "language": "en", "new": 1}), encoding="utf-8")
        user = self.dir / "data" / "config.json"
        self.assertEqual(plugins.load_config(user, release)["language"], "en")
        plugins.save_config_value("language", "de", user)
        self.assertEqual(json.loads(user.read_text(encoding="utf-8")), {"language": "de"})
        self.assertEqual(plugins.load_config(user, release),
                         {**plugins.DEFAULT_CONFIG, "name": "Kiadás", "language": "de", "new": 1})

    def test_data_root(self):
        app = self.dir / "Program Files" / "ParaFactor Board"
        app.mkdir(parents=True)
        local = self.dir / "Local"
        self.assertEqual(plugins.data_root(app, str(local)), app)
        (app / plugins.INSTALLED_MARKER).write_text("", encoding="utf-8")
        self.assertEqual(plugins.data_root(app, str(local)), local / "ParaFactor Board")

    def test_save_config_value_keeps_other_keys(self):
        cfg = self.dir / "config.json"
        cfg.write_text(json.dumps({"name": "Teszt"}), encoding="utf-8")
        plugins.save_config_value("language", "de", cfg)
        self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), {"name": "Teszt", "language": "de"})

    def test_localized_manifest_texts(self):
        self.make("x", {"name": {"hu": "Gyűrűk", "en": "Rings"}, "description": "csak magyar",
                        "actions": [{"label": {"hu": "Indítás", "de": "Start"}, "run": "start.ps1"}]})
        try:
            i18n.set_language("en")
            [p] = plugins.discover(self.dir)
            self.assertEqual((p.name, p.description, p.actions[0].label), ("Rings", "csak magyar", "Indítás"))
            i18n.set_language("de")
            self.assertEqual(plugins.discover(self.dir)[0].actions[0].label, "Start")
        finally:
            i18n.set_language("hu")

    def test_pick(self):
        self.assertEqual(i18n.pick({"en": "A"}, "hu"), "A")
        self.assertEqual(i18n.pick(None), "")
        self.assertEqual(i18n.pick("szöveg", "en"), "szöveg")

    def test_real_jime_manifest(self):
        p = plugins.load_plugin(plugins.PLUGINS_DIR / "jime")
        self.assertTrue(p.ok, p.errors)
        self.assertIsNotNone(p.icon)
        self.assertEqual(p.default_action.run.name, "start.ps1")
        self.assertEqual(p.status.name, "status.py")
        self.assertEqual({a.id for a in p.actions} & {"install", "assets2d", "assets3d"}, {"install", "assets2d", "assets3d"})


if __name__ == "__main__":
    unittest.main()
