"""Exercise the production promotion shell in isolated fixture directories."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash") or ""


@unittest.skipUnless(BASH, "bash is required for promotion fixtures")
class CyberChefPromotionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.installed = base / "CyberChef"
        self.installed.mkdir()
        (self.installed / "old.html").write_text("working installation")
        self.stage = base / "stage"
        (self.stage / "release").mkdir(parents=True)
        (self.stage / "release/new.html").write_text("validated replacement")
        tasks = yaml.safe_load((ROOT / "roles/install-tools/tasks/cyber-chef.yml").read_text())
        block = next(task["block"] for task in tasks if "block" in task)
        promotion = next(task["shell"] for task in block if task["name"] == "Promote staged CyberChef")
        self.script = promotion.replace("{{ cyberchef_stage.path }}", self.stage.as_posix())
        self.script = self.script.replace("/opt/CyberChef", self.installed.as_posix())
        self.assertNotIn("/opt/", self.script)
        self.assertNotIn("{{", self.script)

    def test_promotion_replaces_old_install_only_with_validated_stage(self):
        result = subprocess.run([BASH, "-c", self.script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.installed / "new.html").read_text(), "validated replacement")
        self.assertEqual((self.stage / "previous/old.html").read_text(), "working installation")

    def test_failed_promotion_restores_old_install(self):
        inject_failure = '''mv() {
  case "$1" in */release) return 1 ;; esac
  command mv "$@"
}
'''
        result = subprocess.run([BASH, "-c", inject_failure + self.script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual((self.installed / "old.html").read_text(), "working installation")
        self.assertTrue((self.stage / "release/new.html").exists())


if __name__ == "__main__":
    unittest.main()
