import datetime
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import updater


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return path


class VersionTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(updater.parse_version("26.11.30001"), (26, 11, 30, 1))
        self.assertEqual(updater.parse_version("v26.01.05012"), (26, 1, 5, 12))
        for bad in ("", None, "1.2.3", "26.11.30", "26.11.3001", "26.11.30001x"):
            self.assertIsNone(updater.parse_version(bad), bad)

    def test_is_newer(self):
        self.assertTrue(updater.is_newer("26.11.30002", "26.11.30001"))
        self.assertTrue(updater.is_newer("26.12.01001", "26.11.30999"))
        self.assertTrue(updater.is_newer("27.01.01001", "26.12.31005"))
        self.assertFalse(updater.is_newer("26.11.30001", "26.11.30001"))
        self.assertFalse(updater.is_newer("26.11.29009", "26.11.30001"))
        self.assertTrue(updater.is_newer("26.11.30001", ""))
        self.assertFalse(updater.is_newer("hibas", ""))

    def test_next_version(self):
        day = datetime.date(2026, 11, 30)
        self.assertEqual(updater.next_version(day, []), "26.11.30001")
        self.assertEqual(updater.next_version(day, ["26.11.30001", "26.11.30002", "26.11.29007", "x"]), "26.11.30003")
        self.assertEqual(updater.next_version(datetime.date(2027, 1, 5), ["26.11.30009"]), "27.01.05001")


class GitHubJsonTest(unittest.TestCase):
    def test_release_from_json(self):
        data = {"tag_name": "26.11.30001", "body": "x", "html_url": "page",
                "assets": [{"name": "notes.txt", "browser_download_url": "a"},
                           {"name": "jime-26.11.30001.zip", "browser_download_url": "zipurl"}]}
        r = updater.release_from_json("Org/jime", data)
        self.assertEqual((r.version, r.zip_url, r.repo, r.setup_url), ("26.11.30001", "zipurl", "Org/jime", ""))
        data["assets"].append({"name": "ParaFactor-Board-Setup-26.11.30001.exe", "browser_download_url": "setupurl"})
        self.assertEqual(updater.release_from_json("Org/board", data).setup_url, "setupurl")
        self.assertIsNone(updater.release_from_json("Org/jime", {"tag_name": "26.11.30001", "assets": []}))
        self.assertIsNone(updater.release_from_json("Org/jime", {"tag_name": "v1.0", "assets": data["assets"]}))

    def test_catalog_filters_by_topic(self):
        repos = [{"full_name": "Org/jime", "description": "Rings", "topics": ["parafactor-plugin"]},
                 {"full_name": "Org/board", "description": "", "topics": []},
                 {"full_name": "Org/old", "topics": ["parafactor-plugin"], "archived": True},
                 {"full_name": "Org/catan", "description": None, "topics": ["parafactor-plugin", "x"]}]
        self.assertEqual(updater.catalog_from_json(repos, "parafactor-plugin"), [("Org/catan", ""), ("Org/jime", "Rings")])

    def test_latest_release_404_is_none(self):
        err = updater.urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        with mock.patch.object(updater, "_get_json", side_effect=err):
            self.assertIsNone(updater.latest_release("Org/x"))


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_apply_zip_keeps_protected_paths(self):
        root = self.dir / "root"
        (root / "core").mkdir(parents=True)
        (root / "core" / "config.json").write_text('{"language": "de"}', encoding="utf-8")
        (root / "core" / "old.py").write_text("old", encoding="utf-8")
        z = make_zip(self.dir / "u.zip", {"core/launcher.py": "new", "core/config.json": '{"language": "hu"}',
                                           "plugins/jime/x.py": "no", ".venv/x": "no", "VERSION": "26.11.30001"})
        written = updater.apply_zip(z, root, keep=updater.FRAMEWORK_KEEP)
        self.assertEqual(sorted(written), ["VERSION", "core/launcher.py"])
        self.assertEqual((root / "core" / "config.json").read_text(encoding="utf-8"), '{"language": "de"}')
        self.assertEqual((root / "core" / "old.py").read_text(encoding="utf-8"), "old")
        self.assertFalse((root / "plugins").exists())
        self.assertEqual(updater.read_version_file(root), "26.11.30001")

    def test_apply_zip_rejects_paths_outside(self):
        z = make_zip(self.dir / "bad.zip", {"../evil.txt": "x"})
        with self.assertRaises(ValueError):
            updater.apply_zip(z, self.dir / "t")

    def test_merge_config_adds_only_missing_keys(self):
        cfg = self.dir / "config.json"
        cfg.write_text(json.dumps({"language": "de", "name": "Sajat"}), encoding="utf-8")
        z = make_zip(self.dir / "u.zip", {"core/config.json": json.dumps({"language": "hu", "name": "X", "new": 1})})
        updater.merge_config(z, cfg)
        self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), {"language": "de", "name": "Sajat", "new": 1})

    def test_install_plugin_and_dev_copy_guard(self):
        plugins_dir = self.dir / "plugins"
        z = make_zip(self.dir / "p.zip", {"plugin.json": '{"name": "J"}', "tools/a.py": "a"})
        rel = updater.Release(repo="Org/jime", version="26.11.30001", zip_url="u")
        with mock.patch.object(updater, "download", side_effect=lambda url, dest: Path(z)):
            folder = updater.install_plugin(plugins_dir, rel)
            self.assertEqual(folder, plugins_dir / "jime")
            self.assertTrue((folder / "tools" / "a.py").is_file())
            (folder / ".git").mkdir()
            with self.assertRaises(RuntimeError):
                updater.install_plugin(plugins_dir, rel)

    def test_update_framework_refuses_dev_copy(self):
        (self.dir / ".git").mkdir()
        with self.assertRaises(RuntimeError):
            updater.update_framework(self.dir, updater.Release("Org/board", "26.11.30001", "u"))

    def test_installed_copy_runs_the_installer(self):
        rel = updater.Release("Org/board", "26.11.30004", "zipurl", setup_url="setupurl")
        with mock.patch.object(updater, "download", side_effect=lambda url, dest: Path(dest)) as dl, \
                mock.patch.object(updater.os, "startfile", create=True) as start:
            updater.update_framework(self.dir, rel, installed=True)
        self.assertEqual(dl.call_args[0][0], "setupurl")
        self.assertTrue(start.call_args[0][0].endswith("ParaFactor-Board-Setup-26.11.30004.exe"))
        self.assertEqual(start.call_args[1]["arguments"], updater.SETUP_ARGS)
        self.assertFalse((self.dir / "VERSION").exists())
        with self.assertRaises(RuntimeError):
            updater.update_framework(self.dir, updater.Release("Org/board", "26.11.30004", "zipurl"), installed=True)


if __name__ == "__main__":
    unittest.main()
