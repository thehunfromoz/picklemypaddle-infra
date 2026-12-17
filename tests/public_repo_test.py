"""This repo is public: no private network addresses or personal email addresses in any tracked file.

Decided 11 Dec 2026 (Attila: "keep all of that type of thing private the best way we can").

- IPv4: only loopback, 0.0.0.0 and the documentation ranges (192.0.2.0/24, 198.51.100.0/24,
  203.0.113.0/24, RFC 5737) may appear. LAN (10/8, 172.16/12, 192.168/16), Tailscale (100.64/10) and
  any other real address fail. Version-like numbers in tests are allowed only on the
  ALLOWED_LINES below.
- Email: only the business's role addresses (@picklemypaddle.com), example domains and GitHub's
  noreply addresses.

Run: python3 -m unittest discover -s tests -p '*_test.py'
"""
import ipaddress
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# A full stop on either side is punctuation; a full stop and a digit is another part of a longer number.
IPV4 = re.compile(r'(?<!\d)(?<!\d\.)(\d{1,3}(?:\.\d{1,3}){3})(?!\.?\d)')
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})')

DOC_RANGES = [ipaddress.ip_network(n) for n in ('192.0.2.0/24', '198.51.100.0/24', '203.0.113.0/24')]
ALLOWED_IPS = {'127.0.0.1', '0.0.0.0'}
EMAIL_DOMAINS = re.compile(r'(^|\.)(picklemypaddle\.com|example\.(com|org|net)|users\.noreply\.github\.com|anthropic\.com)$')
# claude-access.test.sh's made-up inputs for its address check (SCRUM-100): a range edge in each
# private space it must accept or refuse, and invalid strings. None is a real machine.
ALLOWED_LINES = (
    'for a in 100.64.0.9 203.0.113.7 0.0.0.0 255.255.255.255',
    "'203.0.113.7 198.51.100.4' '10.0.0.0/8'",
    "'1.2.3' '1.2.3.4.5' '256.1.1.1'",
)


def tracked_text_files(root: Path = ROOT):
    names = subprocess.run(['git', 'ls-files', '-z'], cwd=root, capture_output=True, text=True, check=True).stdout.split('\0')
    for name in filter(None, names):
        path = root / name
        try:
            yield name, path.read_text()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue  # images and other binaries


def private_details(files) -> list[str]:
    problems = []
    for name, text in files:
        for n, line in enumerate(text.splitlines(), 1):
            if any(allowed in line for allowed in ALLOWED_LINES):
                continue
            for ip in IPV4.findall(line):
                try:
                    addr = ipaddress.ip_address(ip)
                except ValueError:
                    continue  # not an address (e.g. 256.1.1.1)
                if ip in ALLOWED_IPS or any(addr in net for net in DOC_RANGES):
                    continue
                problems.append(f'{name}:{n}: IP address {ip}')
            for m in EMAIL.finditer(line):
                if not EMAIL_DOMAINS.search(m.group(1).lower()):
                    problems.append(f'{name}:{n}: email address {m.group(0)}')
    return problems


class PublicRepoTest(unittest.TestCase):
    def test_no_private_addresses_or_personal_emails_in_tracked_files(self):
        self.assertEqual(private_details(tracked_text_files()), [])

    def test_it_finds_each_kind(self):
        # Invented, and joined at run time so this file passes its own check.
        lan, work, tailnet, public = ('.'.join(p) for p in (
            ('192', '168', '77', '250'), ('10', '99', '99', '99'), ('100', '127', '255', '1'), ('9', '9', '9', '9')))
        personal = 'person' + '@' + 'mac.com'
        sample = [('x.md', f'LAN {lan}\nwork {work}\ntailnet {tailnet}\npublic {public}\n'
                           f'me {personal}\nok 127.0.0.1 0.0.0.0 192.0.2.1 sales@picklemypaddle.com you@example.com\n')]
        self.assertEqual(private_details(sample), [
            f'x.md:1: IP address {lan}',
            f'x.md:2: IP address {work}',
            f'x.md:3: IP address {tailnet}',
            f'x.md:4: IP address {public}',
            f'x.md:5: email address {personal}',
        ])

    def test_it_finds_an_address_next_to_a_full_stop(self):
        lan = '.'.join(('192', '168', '77', '250'))
        for line in (f'The host is {lan}.', f'The host is {lan}. It runs Ubuntu.', f'wait...{lan}'):
            with self.subTest(line=line):
                self.assertEqual(private_details([('x.md', line)]), [f'x.md:1: IP address {lan}'])
        # Five or more parts is a version number or similar, not an address.
        self.assertEqual(private_details([('x.md', f'{lan}.5 and 5.{lan}')]), [])


if __name__ == '__main__':
    unittest.main()
