"""The docs lint (SCRUM-87): the guides and runbooks link to things that exist, and say what the
payments paperwork promised.

- Every relative link in docs/, runbooks/ and the repo's README.md and CLAUDE.md points at a file
  that exists, and a `#heading` link at a heading that exists (GitHub's anchor rules). Links inside
  code blocks and inline code are ignored; web and mailto links aren't fetched.
- The SCRUM-87 facts: the production business settings and "Switching GST on", the postage table
  being dated code, the dated GST entry, Stripe in the deletion runbook, and "Mark paid (test)"
  only ever mentioned as removed.

Run: python3 -m unittest discover -s tests -p '*_test.py'
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted([*ROOT.glob('docs/*.md'), *ROOT.glob('runbooks/*.md'), ROOT / 'README.md', ROOT / 'CLAUDE.md'])

FENCE = re.compile(r'^(```|~~~).*?^\1', re.M | re.S)
INLINE_CODE = re.compile(r'`[^`\n]*`')
LINK = re.compile(r'(?<!!)\[[^\]\n]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
HEADING = re.compile(r'^(#{1,6})\s+(.+?)\s*#*\s*$', re.M)


def prose(text: str) -> str:
    """The text without fenced code blocks or inline code."""
    return INLINE_CODE.sub('', FENCE.sub('', text))


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, markup and punctuation dropped, spaces to hyphens."""
    h = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', heading)  # a link keeps its text
    h = h.replace('`', '').replace('*', '')
    h = h.strip().lower()
    h = re.sub(r'[^\w\- ]', '', h, flags=re.UNICODE)
    return h.replace(' ', '-')


def anchors(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    out = set()
    for _, text in HEADING.findall(FENCE.sub('', path.read_text())):
        base = slug(text)
        n = seen.get(base, 0)
        out.add(base if n == 0 else f'{base}-{n}')
        seen[base] = n + 1
    return out


def broken_links(files=FILES) -> list[str]:
    problems = []
    for f in files:
        for target in LINK.findall(prose(f.read_text())):
            if re.match(r'^[a-z][a-z0-9+.-]*:', target, re.I):  # http:, https:, mailto:
                continue
            path_part, _, anchor = target.partition('#')
            dest = (f.parent / path_part).resolve() if path_part else f
            where = f'{f.relative_to(ROOT)} → {target}'
            if not dest.exists():
                problems.append(f'{where}: no such file')
            elif anchor and dest.suffix == '.md' and anchor not in anchors(dest):
                problems.append(f'{where}: no heading #{anchor}')
    return problems


def read(rel: str) -> str:
    return (ROOT / rel).read_text()


class LinksTest(unittest.TestCase):
    def test_every_relative_link_and_anchor_resolves(self):
        self.assertEqual(broken_links(), [])

    def test_the_lint_finds_a_broken_file_link_and_a_broken_anchor(self):
        # The lint itself can fail: a scratch file with one bad link of each kind.
        scratch = ROOT / 'runbooks' / '_docs_test_scratch.md'
        scratch.write_text('# Top\n\n[ok](#top) [bad](#nowhere) [gone](missing.md) [ok2](deletion.md#5-backups)\n'
                           '`[ignored](nope.md)`\n```\n[ignored](nope.md)\n```\n')
        try:
            self.assertEqual(broken_links([scratch]), [
                'runbooks/_docs_test_scratch.md → #nowhere: no heading #nowhere',
                'runbooks/_docs_test_scratch.md → missing.md: no such file',
            ])
        finally:
            scratch.unlink()

    def test_slugs_follow_github(self):
        self.assertEqual(slug('Switching GST on (SCRUM-81, SCRUM-87)'), 'switching-gst-on-scrum-81-scrum-87')
        self.assertEqual(slug('4. Stripe (SCRUM-82, SCRUM-87)'), '4-stripe-scrum-82-scrum-87')
        self.assertEqual(slug("Claude Code's access (SCRUM-92)"), 'claude-codes-access-scrum-92')


class PaymentsPaperworkTest(unittest.TestCase):
    """SCRUM-87 AC4 and AC5: what the runbooks and as-built must keep saying."""

    def test_production_runbook_lists_the_business_settings_and_how_to_switch_gst_on(self):
        doc = read('runbooks/production-ovh-vps.md')
        for setting in ('BUSINESS_ABN=', 'BUSINESS_NAME=', 'BUSINESS_PAYID=', 'GST_REGISTERED_FROM='):
            self.assertIn(setting, doc)
        self.assertIn('### Switching GST on (SCRUM-81, SCRUM-87)', doc)
        self.assertIn('production refuses to start with a live Stripe key, or a GST date, without it', doc)

    def test_as_built_says_the_postage_table_is_dated_code_and_dates_the_gst_switch(self):
        doc = read('docs/as-built.md')
        self.assertIn('**Postage table:** not a setting', doc)
        self.assertIn('src/pricing/postage-data.ts', doc)
        gst_row = next((line for line in doc.splitlines() if line.startswith('| On GST registration |')), '')
        for part in ('`GST_REGISTERED_FROM` on both hosts', 're-run `install.sh`', 'gstRegisteredFrom'):
            self.assertIn(part, gst_row)
        self.assertIn('We never create Stripe customers', doc)

    def test_deletion_runbook_covers_stripe(self):
        doc = read('runbooks/deletion.md')
        self.assertIn('**We create no Stripe customers**', doc)
        self.assertIn('tests/payments-paperwork.test.ts', doc)
        self.assertIn("we can't delete it from Stripe while it is a payment record", doc)
        self.assertIn("a club's billing email", doc)

    def test_mark_paid_test_is_only_mentioned_as_removed(self):
        for f in FILES:
            text = ' '.join(f.read_text().split())  # a mention may wrap onto the next line
            for m in re.finditer(r'Mark paid \(test\)', text):
                before = text[max(0, m.start() - 40):m.start()]
                self.assertRegex(before, r'removed [^.]*"$', f'{f.relative_to(ROOT)}: …{before}Mark paid (test)')


if __name__ == '__main__':
    unittest.main()
