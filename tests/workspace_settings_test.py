"""Claude Code's workspace permissions and sandbox settings keep the decisions of 16 and 21 Dec 2026.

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


def shell_allowed(command: str) -> bool:
    return any(fnmatch.fnmatchcase(command, r[5:-1]) for r in ALLOW if r.startswith('Bash(')) and not shell_denied(command)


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
        self.assertEqual(SANDBOX.get('excludedCommands'), ['docker *', 'gh *', 'ssh pmp-staging *', 'git push *'])

    # 21 Dec 2026, the working agreement: any non-main branch may be pushed; main, deletes and
    # force-style pushes never are.
    def test_any_non_main_branch_can_be_pushed(self):
        for command in ('git push -q origin scrum-137-working-agreement', 'git push -q -u origin spike-notes',
                        'git push origin feature-x', 'git push -u origin scrum-5-x'):
            self.assertTrue(shell_allowed(command), command)

    def test_main_deletes_and_force_pushes_stay_denied(self):
        for command in ('git push origin main', 'git push -q origin main', 'git push origin HEAD:main',
                        'git push origin scrum-1:main', 'git push origin --delete scrum-1', 'git push origin :scrum-1',
                        'git push origin +scrum-1', 'git push -f origin scrum-1', 'git push --force origin scrum-1',
                        'git push origin v1.0.0', 'git push --tags',
                        # more ways to the same harm (a security review of 21 Dec 2026): another ref name for main,
                        # every branch at once, a mirror, a prune, other programs, another repository
                        'git push origin HEAD:refs/heads/main', 'git push origin refs/heads/main', 'git push -q origin --mirror',
                        'git push -q origin --all', 'git push origin -d scrum-1', 'git push -q origin --prune',
                        'git push --receive-pack=evil origin scrum-1', 'git push --exec=evil origin scrum-1',
                        'git push --repo=../other origin scrum-1'):
            self.assertFalse(shell_allowed(command), command)

    def test_claude_cannot_write_git_hooks(self):
        # A hook is code that runs on the next git command, outside any permission rule.
        self.assertIn('Edit(**/.git/hooks/**)', DENY)
        # The same for the config: a core.hooksPath or core.pager there runs code on the next git command.
        self.assertIn('Edit(**/.git/config)', DENY)

    def test_web_research_and_jira_ticket_work_are_allowed(self):
        for rule in ('WebFetch', 'WebSearch', 'mcp__atlassian__createJiraIssue', 'mcp__atlassian__editJiraIssue'):
            self.assertIn(rule, ALLOW)

    def test_nothing_that_releases_or_changes_settings_is_allowed(self):
        for rule in ('Bash(git tag *)', 'Bash(gh release *)', 'Bash(gh repo edit*)', 'Bash(gh secret *)', 'Bash(gh ruleset *)',
                     'Bash(sudo *)'):
            self.assertIn(rule, DENY)

    def test_the_network_list_has_the_staging_site_and_not_the_admin(self):
        hosts = SANDBOX.get('network', {}).get('allowedDomains', [])
        self.assertIn('home-vps1:8088', hosts)
        self.assertEqual([h for h in hosts if ('home-vps1' in h or 'ts.net' in h) and h != 'home-vps1:8088'], [])
        self.assertNotIn('*', hosts)


if __name__ == '__main__':
    unittest.main()
