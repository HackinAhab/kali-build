import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which('bash') or 'bash'


class BootstrapTests(unittest.TestCase):
    def test_readme_describes_supported_bootstrap(self):
        text = (ROOT / 'README.md').read_text()
        self.assertIn('bash setup.sh', text)
        self.assertIn('apt', text)
        self.assertIn('pinning', text.lower())
        self.assertNotIn('pip install ansible', text)

    def test_requirements_declare_roles_and_collections(self):
        text = (ROOT / 'requirements.yml').read_text()
        self.assertIn('roles:', text)
        self.assertIn('gantsign.visual-studio-code', text)
        self.assertIn('collections:', text)
        self.assertIn('community.general', text)
        self.assertIn('community.docker', text)

    def test_runs_from_any_directory_and_forwards_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bindir = tmp / 'bin'
            bindir.mkdir()
            log = tmp / 'calls'
            for name in ('ansible', 'ansible-galaxy', 'ansible-playbook', 'sudo'):
                (bindir / name).write_text(
                    '#!/usr/bin/env bash\nprintf "%s\\n" "${0##*/}|$PWD|$*" >> "$BOOTSTRAP_LOG"\n',
                    encoding='utf-8')
                (bindir / name).chmod(0o755)
            env = os.environ.copy()
            env['PATH'] = str(bindir) + os.pathsep + env['PATH']
            env['BOOTSTRAP_LOG'] = str(log)
            result = subprocess.run([BASH, str(ROOT / 'setup.sh'), '--tags', 'hello world'],
                                    cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = log.read_text().splitlines()
            self.assertTrue(any(line.startswith('ansible-playbook|') and
                                'main.yml' in line and '--ask-become-pass' in line and
                                '--tags hello world' in line for line in calls), calls)
            self.assertTrue(all('/'.join(ROOT.parts[-4:]).lower() in line.lower()
                                for line in calls), calls)

    def test_missing_ansible_uses_apt_and_stops_on_failure(self):
        if shutil.which('ansible'):
            self.skipTest('requires ansible to be absent from PATH')
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bindir = tmp / 'bin'
            bindir.mkdir()
            log = tmp / 'calls'
            (bindir / 'sudo').write_text(
                '#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$BOOTSTRAP_LOG"\nexit 42\n')
            (bindir / 'ansible-galaxy').write_text(
                '#!/usr/bin/env bash\nprintf "galaxy\\n" >> "$BOOTSTRAP_LOG"\n')
            for path in bindir.iterdir():
                path.chmod(0o755)
            env = os.environ.copy()
            env['PATH'] = str(bindir) + os.pathsep + env['PATH']
            env['BOOTSTRAP_LOG'] = str(log)
            result = subprocess.run([BASH, str(ROOT / 'setup.sh')], cwd=tmp,
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 42, result.stderr)
            self.assertEqual(log.read_text().splitlines(), ['apt update'])

    def test_galaxy_failure_stops_before_playbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bindir = tmp / 'bin'
            bindir.mkdir()
            log = tmp / 'calls'
            for name, status in [('ansible', 0), ('ansible-galaxy', 17),
                                 ('ansible-playbook', 0)]:
                (bindir / name).write_text(
                    '#!/usr/bin/env bash\nprintf "%s\\n" "${0##*/}" >> "$BOOTSTRAP_LOG"\n'
                    f'exit {status}\n')
                (bindir / name).chmod(0o755)
            env = os.environ.copy()
            env['PATH'] = str(bindir) + os.pathsep + env['PATH']
            env['BOOTSTRAP_LOG'] = str(log)
            result = subprocess.run([BASH, str(ROOT / 'setup.sh')], cwd=tmp,
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 17, result.stderr)
            self.assertEqual(log.read_text().splitlines(), ['ansible-galaxy'])


if __name__ == '__main__':
    unittest.main()
