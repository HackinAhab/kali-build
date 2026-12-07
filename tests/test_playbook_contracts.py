"""Static Ansible contracts; these do not replace a Kali integration run."""
from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


def walk(tasks):
    for task in tasks:
        yield task
        for section in ("block", "rescue", "always"):
            yield from walk(task.get(section, []))


class PlaybookContractTests(unittest.TestCase):
    def test_release_downloads_finish_before_cleanup_even_on_failure(self):
        tasks = load("roles/install-tools/tasks/github-repos.yml")
        blocks = [task for task in tasks if "block" in task and "always" in task]
        self.assertEqual(len(blocks), 1, "Downloads need a guaranteed cleanup block")
        block = blocks[0]
        downloads = [task for task in walk(block["block"])
                     if "Downloading github releases" == task.get("name")]
        self.assertEqual(len(downloads), 1)
        self.assertNotEqual(downloads[0].get("poll"), 0, "Do not leave downloads unobserved")
        self.assertIn("ansible.builtin.command", downloads[0])
        self.assertTrue(any(task.get("ansible.builtin.file", {}).get("state") == "absent"
                            for task in block["always"]))

    def test_vscode_users_belong_to_vscode_role(self):
        roles = load("main.yml")[0]["roles"]
        vscode = next(role for role in roles if role["role"] == "gantsign.visual-studio-code")
        self.assertTrue(vscode.get("users"), "Extensions must be scoped to their consuming role")
        terminal = next(role for role in roles if role["role"] == "roles/customize-terminal")
        self.assertNotIn("users", terminal)

    def test_cloning_does_not_discard_local_changes(self):
        tasks = load("roles/install-tools/tasks/github-repos.yml")
        git = next(task.get("ansible.builtin.git", task.get("git")) for task in tasks
                   if "git" in task or "ansible.builtin.git" in task)
        self.assertFalse(git.get("force", False))

    def test_chisel_windows_selector_matches_zip_releases(self):
        releases = load("roles/install-tools/vars/main.yml")["github_releases"]
        selector = next(item["regex"] for item in releases
                        if item["repo"] == "jpillora/chisel" and "windows" in item["regex"])
        self.assertIsNotNone(re.search(selector, "chisel_1.12.0_windows_amd64.zip"))


if __name__ == "__main__":
    unittest.main()
