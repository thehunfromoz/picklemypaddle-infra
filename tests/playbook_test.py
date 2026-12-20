"""The disaster recovery playbook (SCRUM-44): the run-sheets, deployment guide and recovery plan
only name commands that exist, say honestly what has and hasn't been tested, and cover what was
promised.

- Every `install.sh --flag`, `update.sh <subcommand>`, `ssh pmp-staging <command>` and
  `dist/cli/<name>.js` the playbook names exists in the script it points at.
- The six run-sheets exist, each ends with one "Last tested:" line that is `never` or a dated
  result (no drill is claimed without a date), and the plan says plainly that it has never been drilled.
- The deployment guide gives a production equivalent for every staging command.
- The recovery plan has each scenario SCRUM-44 listed, the backup plan states the 30-day limit and
  that nothing is copied outside OVH, and the tested/untested facts are stated.

Run: python3 -m unittest discover -s tests -p '*_test.py'
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_SHEETS = (ROOT / 'runbooks/run-sheets.md').read_text()
DEPLOYMENT = (ROOT / 'runbooks/deployment-guide.md').read_text()
RECOVERY = (ROOT / 'runbooks/disaster-recovery.md').read_text()
PLAYBOOK = {'run-sheets': RUN_SHEETS, 'deployment-guide': DEPLOYMENT, 'disaster-recovery': RECOVERY}

STAGING_INSTALL = (ROOT / 'staging/install.sh').read_text()
PRODUCTION_INSTALL = (ROOT / 'production/install.sh').read_text()
PRODUCTION_UPDATE = (ROOT / 'production/update.sh').read_text()
PMP_STAGING = (ROOT / 'staging/pmp-staging').read_text()

DATED_RESULT = r'\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}'


def flags_of(script: str) -> set[str]:
    """The `--flag)` or `--flag|…)` cases a script accepts."""
    out = set()
    for line in script.splitlines():
        m = re.match(r'^\s*((?:--[a-z-]+\|?)+)\)?', line)
        if m and re.match(r'^\s*--[a-z-]+(\|--[a-z-]+)*\)', line):
            out.update(m.group(1).split('|'))
    return {f.strip('|') for f in out}


def staging_commands() -> set[str]:
    """The top-level commands `pmp-staging` answers (status, logs, …)."""
    block = PMP_STAGING.split('case "$cmd" in', 1)[-1] if 'case "$cmd" in' in PMP_STAGING else PMP_STAGING
    return set(re.findall(r'^  ([a-z]+(?:\|[a-z]+)*)\)', block, re.M)) and {
        w for group in re.findall(r'^  ([a-z]+(?:\|[a-z]+)*)\)', block, re.M) for w in group.split('|')}


def cli_names() -> set[str]:
    m = re.search(r'case "\$name" in\s*\n\s*([a-z|-]+)\)', PMP_STAGING)
    return set(m.group(1).split('|')) if m else set()


def sheets() -> dict[int, str]:
    parts = re.split(r'^## (\d)\. ', RUN_SHEETS, flags=re.M)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


class NamedCommandsExist(unittest.TestCase):
    def test_the_scripts_are_parsed(self):
        self.assertIn('--set-admin-logins', flags_of(STAGING_INSTALL))
        self.assertIn('--check', flags_of(PRODUCTION_INSTALL))
        self.assertTrue({'status', 'logs', 'smoke', 'cli', 'sql'} <= staging_commands(), staging_commands())
        self.assertIn('crm-resync', cli_names())

    def test_every_install_flag_named_exists_in_that_script(self):
        known = {'staging': flags_of(STAGING_INSTALL), 'production': flags_of(PRODUCTION_INSTALL)}
        problems = []
        for name, text in PLAYBOOK.items():
            for stack, flag in re.findall(r'(staging|production)/install\.sh\s+(--[a-z-]+)', text):
                if flag not in known[stack]:
                    problems.append(f'{name}: {stack}/install.sh {flag}')
        self.assertEqual(problems, [])

    def test_every_update_subcommand_named_exists(self):
        problems = []
        for name, text in PLAYBOOK.items():
            for sub in re.findall(r'update\.sh\s+(status|check|deploy|rollback|[a-z]+)', text):
                if not re.search(rf'^\s*{sub}\)', PRODUCTION_UPDATE, re.M):
                    problems.append(f'{name}: update.sh {sub}')
        self.assertEqual(problems, [])

    def test_every_staging_command_named_exists(self):
        problems = []
        for name, text in PLAYBOOK.items():
            for cmd in re.findall(r'ssh pmp-staging ([a-z]+)', text):
                if cmd not in staging_commands():
                    problems.append(f'{name}: ssh pmp-staging {cmd}')
        self.assertEqual(problems, [])

    def test_every_cli_named_exists(self):
        problems = []
        for name, text in PLAYBOOK.items():
            for cli in re.findall(r'dist/cli/([a-z-]+)\.js', text):
                if cli not in cli_names():
                    problems.append(f'{name}: dist/cli/{cli}.js')
        self.assertEqual(problems, [])


class RunSheets(unittest.TestCase):
    def test_all_six_exist(self):
        self.assertEqual(sorted(sheets()), [1, 2, 3, 4, 5, 6])

    def test_each_has_one_last_tested_line_that_is_never_or_dated(self):
        for number, body in sheets().items():
            lines = re.findall(r'^\*\*Last tested: (.+?)\*\*', body, re.M)
            self.assertEqual(len(lines), 1, f'sheet {number} needs exactly one "Last tested" line')
            self.assertTrue(re.match(rf'never|{DATED_RESULT}\b.+', lines[0]), f'sheet {number}: {lines[0]!r}')

    def test_nothing_claims_a_drill_that_has_not_been_run(self):
        # While every sheet says "never", no prose may say a human has restored or rebuilt.
        if all(re.search(r'\*\*Last tested: never', b) for b in sheets().values()):
            self.assertNotRegex(RUN_SHEETS + RECOVERY, r'(?i)\b(was|were|has been|have been) (drilled|rehearsed)\b')
        self.assertIn('never been drilled', RECOVERY)
        self.assertIn('no human has restored', (RUN_SHEETS + RECOVERY).lower())

    def test_each_step_sheet_says_what_to_expect(self):
        for number, body in sheets().items():
            self.assertIn('Expect', body, f'sheet {number} never says what you should see')


class DeploymentGuide(unittest.TestCase):
    def test_every_staging_command_has_a_production_equivalent(self):
        missing = [c for c in sorted(staging_commands() - {'help'})
                   if not re.search(rf'^\| `ssh pmp-staging {c}\b', DEPLOYMENT, re.M)]
        self.assertEqual(missing, [])

    def test_every_staging_cli_has_a_production_row_or_a_warning(self):
        for cli in cli_names():
            self.assertIn(cli, DEPLOYMENT, cli)
        self.assertRegex(DEPLOYMENT, r'backdate-order[^|]*\|\s*\*\*Never on production')

    def test_says_who_changes_settings_in_production(self):
        self.assertIn('Only you, on the VPS', DEPLOYMENT)
        self.assertIn('ADMIN_LOGINS', DEPLOYMENT)


class RecoveryPlan(unittest.TestCase):
    def test_has_each_scenario_the_story_listed(self):
        for heading in ('The VPS is lost, down or compromised', 'A secret has leaked',
                        'An account is locked out or taken over', 'The domain expires or is hijacked',
                        'A release is bad', 'Order data is lost or corrupted',
                        'The Mac, or the SSH key, is lost or stolen'):
            self.assertTrue(re.search(rf'^### {re.escape(heading)}$', RECOVERY, re.M), f'missing scenario: {heading}')

    def test_each_scenario_says_how_to_detect_and_recover(self):
        for title, body in re.findall(r'^### (.+?)\n(.*?)(?=^#{1,3} |\Z)', RECOVERY, re.M | re.S):
            if title in ('A secret has leaked', 'An account is locked out or taken over',
                         'A service we depend on is down', 'You are unavailable', 'Staging (home-vps1) is lost'):
                continue
            self.assertIn('**Detect:**', body, title)
            self.assertRegex(body, r'\*\*(Recover|Do)', title)
            self.assertIn('**Target:**', body, title)

    def test_backup_plan_states_the_limits_plainly(self):
        plan = RECOVERY.split('## Backup plan', 1)[1].split('\n## ', 1)[0]
        self.assertIn('30 days', plan)
        self.assertIn('no copy outside OVH', plan)
        self.assertIn('No human has restored a', plan)
        self.assertIn('A failed backup is silent', plan)

    def test_targets_are_marked_as_proposed(self):
        self.assertIn('proposed, not measured', RECOVERY)

    def test_names_where_recovery_material_lives_but_not_what_it_is(self):
        self.assertIn('Apple Passwords', RECOVERY)
        self.assertIn('iCloud Notes', RECOVERY)
        self.assertNotRegex(RECOVERY, r'(?i)(password|passphrase|token|secret)\s*[:=]\s*\S{8,}')


if __name__ == '__main__':
    unittest.main()
