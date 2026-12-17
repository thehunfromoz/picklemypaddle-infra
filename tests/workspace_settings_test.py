"""Claude Code's workspace permissions and sandbox settings keep the decisions of 16 Dec 2026.

See runbooks/claude-code-mac.md, "Sandbox". Run: python3 -m unittest discover -s tests -p '*_test.py'
"""
import fnmatch
import json
import unittest
from pathlib import Path

SETTINGS = json.loads(
    (Path(__file__).resolve().parent.parent / 'workspace/.claude/settings.json').read_text())
DENY = SETTINGS['permissions']['deny']
ALLOW = SETTINGS['permissions']['allow']
SANDBOX = SETTINGS.get('sandbox', {})
ENV = '.' + 'env'


def shell_denied(command: str) -> bool:
    return any(fnmatch.fnmatchcase(command, r[5:-1]) for r in DENY if r.startswith('Bash('))


class WorkspaceSettingsTest(unittest.TestCase):
    def test_claude_cannot_edit_its_own_settings(self):
        for rule in ('Edit(**/.claude/settings.json)', 'Edit(**/.claude/settings.local.json)'):
            self.assertIn(rule, DENY)

    def test_committed_templates_can_be_named(self):
        self.assertFalse(shell_denied(f'git add staging/{ENV}.example'))
        self.assertFalse(shell_denied(f'git add {ENV}.example'))

    def test_real_env_files_stay_denied(self):
        for command in (f'cat staging/{ENV}', f'cat {ENV}', f'cat staging/{ENV} -n', f'cat {ENV} -n',
                        f'cat staging/{ENV}.local', f'cat {ENV}.local'):
            self.assertTrue(shell_denied(command), command)

    def test_single_test_and_typecheck_runs_are_allowed(self):
        for rule in ('Bash(pnpm vitest *)', 'Bash(npx vitest *)', 'Bash(npx tsc *)'):
            self.assertIn(rule, ALLOW)

    def test_no_retry_outside_the_sandbox(self):
        self.assertIs(SANDBOX.get('allowUnsandboxedCommands'), False)

    def test_only_the_agreed_commands_run_outside_the_sandbox(self):
        self.assertEqual(SANDBOX.get('excludedCommands'), ['docker *', 'gh *', 'ssh pmp-staging *', 'git push origin scrum-*', 'git push -u origin scrum-*', 'git push -q origin scrum-*', 'git push -q -u origin scrum-*', 'git push --force-with-lease origin scrum-*'])

    def test_the_network_list_has_the_staging_site_and_not_the_admin(self):
        hosts = SANDBOX.get('network', {}).get('allowedDomains', [])
        self.assertIn('home-vps1:8088', hosts)
        self.assertEqual([h for h in hosts if ('home-vps1' in h or 'ts.net' in h) and h != 'home-vps1:8088'], [])
        self.assertNotIn('*', hosts)


if __name__ == '__main__':
    unittest.main()
