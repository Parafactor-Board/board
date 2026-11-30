import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import i18n
import plugin_env
import plugins


class PluginEnvTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.root = self.dir / "root"
        self.plugin = self.dir / "game"
        self.plugin.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_needs_install_follows_the_stamp(self):
        self.assertFalse(plugin_env.needs_install(self.plugin, "game", self.root))   # no requirements.txt
        (self.plugin / "requirements.txt").write_text("numpy\n")
        self.assertTrue(plugin_env.needs_install(self.plugin, "game", self.root))
        stamp = plugin_env.stamp_file(self.root, "game")
        stamp.parent.mkdir(parents=True)
        stamp.write_text("numpy\n")
        with mock.patch("plugin_env.packages_missing", return_value=[]):
            self.assertFalse(plugin_env.needs_install(self.plugin, "game", self.root))
        (self.plugin / "requirements.txt").write_text("numpy\nPillow\n")
        self.assertTrue(plugin_env.needs_install(self.plugin, "game", self.root))
        stamp.write_text("numpy\nPillow\n")
        with mock.patch("plugin_env.packages_missing", return_value=["Pillow"]):
            self.assertTrue(plugin_env.needs_install(self.plugin, "game", self.root))   # stamp agrees, package is absent

    def test_apply_language_uses_keret_lang(self):
        i18n.set_language("hu")
        with mock.patch.dict(os.environ, {"KERET_LANG": "en"}):
            plugin_env.apply_language()
        self.assertEqual(i18n._("Enter: bezárás"), "Enter: close")
        self.assertEqual(i18n._("Csomagok telepítése..."), "Installing packages...")
        i18n.set_language("hu")

    def test_install_writes_stamp_only_on_success(self):
        (self.plugin / "requirements.txt").write_text("numpy\n")
        with mock.patch("subprocess.call", return_value=1):
            plugin_env.install(self.plugin, "game", self.root)
        self.assertFalse(plugin_env.stamp_file(self.root, "game").exists())
        with mock.patch("subprocess.call", return_value=0):
            plugin_env.install(self.plugin, "game", self.root)
        self.assertFalse(plugin_env.needs_install(self.plugin, "game", self.root))

    def test_launch_wraps_only_when_needed(self):
        (self.plugin / "run.py").write_text("")
        p = plugins.Plugin(id="game", path=self.plugin, name="Game")
        action = plugins.Action(id="a", label="A", run=self.plugin / "run.py")
        with mock.patch("subprocess.Popen") as popen:
            plugins.launch(p, action, self.root)
            self.assertNotIn("plugin_env.py", " ".join(popen.call_args[0][0]))
            (self.plugin / "requirements.txt").write_text("numpy\n")
            plugins.launch(p, action, self.root)
            cmd = popen.call_args[0][0]
            self.assertTrue(cmd[1].endswith("plugin_env.py"))
            self.assertEqual(cmd[2:6], [str(self.root), str(self.plugin), "game", "--"])
            self.assertEqual(cmd[-1], str(self.plugin / "run.py"))


if __name__ == "__main__":
    unittest.main()
