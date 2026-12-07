import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1] / 'roles/install-tools/tasks'


def tasks(name):
    return yaml.safe_load((ROOT / name).read_text(encoding='utf-8'))


def flatten(items):
    for item in items:
        yield item
        for key in ('block', 'rescue', 'always'):
            yield from flatten(item.get(key, []))


class DeploymentSafetyTests(unittest.TestCase):
    def test_bloodhound_preserves_credentials_and_refreshes_compose(self):
        items = list(flatten(tasks('docker-tools.yml')))
        compose = next((t for t in items if t.get('copy', {}).get('dest') == '/opt/bloodhound/docker-compose.yml'), None)
        self.assertIsNotNone(compose, 'compose must be copied independently')
        assert compose is not None
        self.assertNotIn('when', compose)
        self.assertEqual(compose['copy'].get('force'), '{{ bloodhound_update_compose }}')
        self.assertTrue(compose['copy'].get('backup'))
        defaults = yaml.safe_load((ROOT.parent / 'defaults/main.yml').read_text())
        self.assertIs(defaults.get('bloodhound_update_compose'), False)
        env = next(t for t in items if t.get('copy', {}).get('dest') == '/opt/bloodhound/.env')
        self.assertIs(env['copy'].get('force'), False)
        self.assertEqual(env['copy'].get('mode'), '0600')
        self.assertTrue(env.get('no_log'))
        self.assertNotIn('content', env['copy'], 'Preserve the bundled non-secret settings')
        self.assertTrue(env['copy'].get('remote_src'))
        self.assertTrue(any(t.get('copy', {}).get('src', '').endswith('/bloodhound/.env')
                            for t in items), 'Stage the existing environment defaults before changing passwords')
        generate = next(t for t in items if t['name'] == 'Generate Bloodhound password')
        self.assertTrue(generate.get('no_log'))
        self.assertIn('bloodhound_installed.stat.exists', generate.get('when', ''))

    def test_gowitness_initialization_never_overwrites_database(self):
        items = list(flatten(tasks('docker-tools.yml')))
        copies = [t['copy'] for t in items if 'copy' in t and 'gowitness' in str(t['copy'])]
        self.assertEqual(len(copies), 1)
        self.assertTrue(any(c.get('src', '').endswith('/gowitness/docker-compose.yml') for c in copies))
        database = next(t for t in items if t.get('file', {}).get('path') == '/opt/gowitness/gowitness.sqlite3')
        self.assertEqual(database['file'].get('state'), 'touch')
        self.assertIn('not gowitness_database.stat.exists', database.get('when', ''))
        self.assertTrue(any(t.get('file', {}).get('path') == '/opt/gowitness/screenshots' for t in items))

    def test_cyberchef_stages_and_validates_before_promotion(self):
        items = list(flatten(tasks('cyber-chef.yml')))
        names = [item['name'] for item in items]
        self.assertIn('Validate CyberChef release asset', names)
        self.assertIn('Validate staged CyberChef HTML', names)
        self.assertIn('Promote staged CyberChef', names)
        self.assertLess(names.index('Validate staged CyberChef HTML'), names.index('Promote staged CyberChef'))
        self.assertTrue(any('always' in item for item in tasks('cyber-chef.yml')))
        cleanup = next(t for t in items if t['name'] == 'Clean CyberChef staging directory')
        self.assertIn('cyberchef_promotion', cleanup['when'])
        text = (ROOT / 'cyber-chef.yml').read_text(encoding='utf-8')
        self.assertIn('api.github.com/repos/gchq/CyberChef/releases/latest', text)
        self.assertIn('.cyberchef-version', text)


if __name__ == '__main__':
    unittest.main()
