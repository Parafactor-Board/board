import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import plugins
import table_screen as ts

MON = {"device": r"\\.\DISPLAY2", "x": 2560, "y": 0, "w": 3840, "h": 2160, "primary": False}


class TableScreenTest(unittest.TestCase):
    def test_clamp_keeps_a_visible_part(self):
        self.assertEqual(ts.clamp_insets({"left": -1, "top": 0.9}), {"left": 0.0, "top": ts.MAX_COVER, "right": 0.0,
                                                                     "bottom": 0.0})
        i = ts.clamp_insets({"left": 0.45, "right": 0.45})
        self.assertAlmostEqual(1 - i["left"] - i["right"], ts.MIN_VISIBLE)
        self.assertEqual(ts.clamp_insets(None), {e: 0.0 for e in ts.EDGES})

    def test_visible_rect_uneven_cover(self):
        insets = {"left": 0.025, "top": 0.05, "right": 0.1, "bottom": 0.0}
        self.assertEqual(ts.visible_rect(MON, insets), [2560 + 96, 108, 3456 - 96, 2052])

    def test_env_value_follows_the_monitor(self):
        saved = ts.entry(MON, {"left": 0.1, "top": 0, "right": 0, "bottom": 0})
        moved = dict(MON, x=0, w=1920, h=1080)
        data = json.loads(ts.env_value(saved, [moved]))
        self.assertTrue(data["connected"])
        self.assertEqual(data["visible"], [192, 0, 1728, 1080])
        left = {"device": "L", "x": -1440, "y": -758, "w": 1440, "h": 2560, "primary": False}
        self.assertEqual(json.loads(ts.env_value(saved, [moved, left]))["desktop_origin"], [-1440, -758])
        gone = json.loads(ts.env_value(saved, []))
        self.assertFalse(gone["connected"])
        self.assertEqual(gone["monitor"], [2560, 0, 3840, 2160])
        self.assertIsNone(ts.env_value(None, [MON]))
        self.assertIsNone(ts.env_value({}, [MON]))

    def test_env_passed_to_plugins(self):
        d = Path(tempfile.mkdtemp())
        cfg = d / "config.json"
        load = plugins.load_config
        # without the release's core/config.json, which in a developer copy is this machine's own settings
        try:
            with mock.patch.object(plugins, "load_config", lambda path: load(path, defaults=None)):
                self.assertNotIn("KERET_TABLE_SCREEN", plugins._env(d, cfg))
                plugins.save_config_value("table_screen", ts.entry(MON, ts.DEFAULT_INSETS), cfg)
                data = json.loads(plugins._env(d, cfg)["KERET_TABLE_SCREEN"])
            self.assertEqual(data["device"], MON["device"])
            self.assertEqual(set(data), {"device", "connected", "monitor", "visible", "insets", "desktop_origin"})
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
