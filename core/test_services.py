import json
import tempfile
import unittest
from pathlib import Path

import services
from plugins import Field, Plugin, Service

KEY = Field("key", "API-kulcs", secret=True)
URL = Field("url", "Szervercím", "http://127.0.0.1:8020")


class ServicesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_games_share_one_entry_per_service(self):
        games = [Plugin("a", self.root, name="Kávézó", services=[Service("openai", "OpenAI", [KEY]),
                                                                 Service("xtts", "XTTS", [URL])]),
                 Plugin("b", self.root, name="Istenek", services=[
                     Service("openai", "Open AI", [Field("key", "Kulcs", secret=True), Field("org", "Szervezet")])]),
                 Plugin("c", self.root, name="Hibás", errors=["x"], services=[Service("azure", "Azure", [KEY])])]
        found = services.catalog(games)
        self.assertEqual([(s.id, s.name, users) for s, users in found],
                         [("openai", "OpenAI", ["Kávézó", "Istenek"]), ("xtts", "XTTS", ["Kávézó"])])
        self.assertEqual([(f.id, f.label) for f in found[0][0].fields], [("key", "API-kulcs"), ("org", "Szervezet")])
        self.assertEqual(len(games[0].services[0].fields), 1)   # the manifests themselves stay as declared

    def test_store_round_trip_keeps_only_text_values(self):
        self.assertEqual(services.load(self.root), {})
        services.save(self.root, {"openai": {"key": " titok ", "empty": " "}, "xtts": {"url": "http://a:1"},
                                  "Bad Id": {"key": "x"}, "azure": "nem mezők", "google": {"key": 5, "../x": "y"}})
        path = self.root / "userdata" / "services.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                         {"openai": {"key": "titok"}, "xtts": {"url": "http://a:1"}})
        self.assertEqual(services.load(self.root), {"openai": {"key": "titok"}, "xtts": {"url": "http://a:1"}})
        self.assertEqual([p.name for p in path.parent.iterdir()], ["services.json"])
        path.write_text("{nem json", encoding="utf-8")
        self.assertEqual(services.load(self.root), {})

    def test_check(self):
        self.assertEqual(services.check(URL, " https://example.org:8020/tts/ "), "https://example.org:8020/tts")
        for bad in ("example.org", "ftp://example.org", "http://user:pw@example.org", "http://example.org?key=1",
                    "http://exa mple.org", "http://example.org:0", "http://[::1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                services.check(URL, bad)
        self.assertEqual(services.check(KEY, " sk-abc_123 "), "sk-abc_123")
        for bad in ("két szó", "ékezetes", "a" * 2001, "sor\ntörés"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                services.check(KEY, bad)
        self.assertEqual(services.check(Field("region", "Régió"), "westeurope"), "westeurope")

    def test_export_without_secrets_and_import_merges(self):
        entries = [(Service("openai", "OpenAI", [KEY]), ["A"]), (Service("xtts", "XTTS", [URL, KEY]), ["A"])]
        data = {"openai": {"key": "titok"}, "xtts": {"url": "http://a:1", "key": "jelszo"},
                "regi": {"token": "ismeretlen"}}
        self.assertEqual(services.public(data, entries), {"xtts": {"url": "http://a:1"}})
        path = self.root / "services.json"
        services.export_file(path, data)
        self.assertEqual(services.import_file(path), data)
        local = {"openai": {"key": "helyi", "org": "marad"}, "azure": {"key": "marad"}}
        self.assertEqual(services.merge(local, services.public(data, entries)),
                         {"openai": {"key": "helyi", "org": "marad"}, "azure": {"key": "marad"},
                          "xtts": {"url": "http://a:1"}})
        self.assertEqual(services.merge(local, data)["openai"], {"key": "titok", "org": "marad"})
        for text in ("{", "[]", json.dumps({"format": "más", "services": data}),
                     json.dumps({"format": services.FORMAT, "services": {"xtts": {"url": "http://u:p@gonosz.example"}}}),
                     json.dumps({"format": services.FORMAT, "services": {"Bad Id": {"key": "x"}}})):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaises(ValueError):
                services.import_file(path)
        with self.assertRaises(ValueError):
            services.import_file(self.root / "nincs.json")


if __name__ == "__main__":
    unittest.main()
