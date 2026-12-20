# Deployment guide: from a merged change to the live site

Jira: SCRUM-44. Read this to understand how a change reaches customers and who does what at each
step. The step-by-step jobs are in the [run-sheets](run-sheets.md); what to do when something
breaks is in the [disaster recovery plan](disaster-recovery.md); where every account, server and
secret lives is in [as-built](../docs/as-built.md).

## The path

```
change (pull request) ─► CI: lint, tests, image build, vulnerability scan ─► merge to main
        │
        ▼
GitHub Container Registry: the image is published as :staging and :<commit>
        │
        ▼
STAGING (home-vps1, a VM on the Mac Studio): picks the new image up within about 2 minutes,
health-checks it, runs the smoke tests, rolls back if they fail, posts a green/red tick on the commit
        │                                                       you do UAT here
        ▼
you publish a GitHub Release vX.Y.Z on the repo ─► CI re-tags that same image (no rebuild)
        │
        ▼
PRODUCTION (OVH VPS, Sydney): you run `update.sh deploy vX.Y.Z` on the VPS by hand ─► pull, health
check, live-site checks, rolls back by itself if anything fails
```

Three rules hold the path together:

1. **Production runs release tags only.** Never `:staging`, never a commit. A release is the same image
   staging already ran, so what you tested is what goes live.
2. **Nothing deploys itself to production.** There is no timer. A deploy is a command you type, after
   you read the compare link it prints.
3. **Every deploy can be undone** by `update.sh rollback`, and a failed deploy undoes itself.

## Who does what

| Step | Who | Where |
| --- | --- | --- |
| Write, test, review, merge a change inside an approved batch | Claude | The Mac Studio (Claude Code) and GitHub |
| Watch staging go green, fix forward or revert | Claude | `ssh pmp-staging status`, the commit's tick |
| Apply a change to the staging stack files (`staging/`) | Claude, after you merge | `ssh pmp-staging install` |
| UAT on staging, sign-off | You | Staging in your browser |
| Publish a release (a `v*` tag) | **You only** (a ruleset stops anyone else) | GitHub → Releases |
| Deploy to production, roll back, change production settings | **You only** | An SSH session on the VPS |
| Anything on the VPS | **You only** | Claude has no route to it |

Claude reaches staging only through `ssh pmp-staging <command>` (over Tailscale, so only while it
is up on the Mac). It cannot reach the VPS, GitHub's settings, or any secret.

## Production commands, matched to the staging ones

The admin handbook and Claude's staging commands use `ssh pmp-staging …`. Production has no such
shortcut: you run the equivalent on the VPS over SSH (`ssh ubuntu@<the VPS address>`). The
"**Tested on production**" column is honest: until orders are switched on, several of these have
nothing to act on.

| On staging | On production | Tested on production |
| --- | --- | --- |
| `ssh pmp-staging status` | `sudo /opt/picklemypaddle/production/update.sh status`, then `sudo docker compose -p pmp-production ps`, then `curl -s https://www.picklemypaddle.com/version.txt`. With orders on, add `sudo docker compose -p pmp-production exec -T integrations wget -qO- http://127.0.0.1:8080/api/status` | status and ps: yes. The API check: no (orders are off) |
| `ssh pmp-staging logs <service> [n]` | `sudo docker compose -p pmp-production logs --tail <n> <service>` with `gateway`, `site`, `integrations` or `postgres` | gateway and site: yes |
| `ssh pmp-staging update` | There is no updater. Deploy by hand: [run-sheet 2](run-sheets.md#2-deploy-or-update-the-production-stack-and-roll-back-a-bad-release) | yes (CI and the first deploys) |
| `ssh pmp-staging retry <image>` | There is no "known bad" list. A failed deploy is logged in `sudo cat /var/lib/pmp-production/site.failed`; deploy again | yes |
| `ssh pmp-staging smoke` | `sudo /opt/picklemypaddle/production/update.sh check` (the live-site checks, changes nothing). The full smoke suite places test orders, so it runs on staging only | `check`: yes |
| `ssh pmp-staging install [--check]` | `cd ~/picklemypaddle-infra && git pull && sudo ./production/install.sh [--check]` | yes |
| `ssh pmp-staging cli crm-resync` / `unpaid-run` / `retention-run [--dry-run]` / `hubspot-setup` | `sudo docker compose -p pmp-production exec -T integrations node dist/cli/<name>.js [args]` (same names and arguments) | **no** (orders are off) |
| `ssh pmp-staging cli backdate-order …` | **Never on production.** It ages an order to show a rule working; it is a test tool | n/a |
| `ssh pmp-staging sql "select …"` | `sudo docker compose -p pmp-production exec -T -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=15000' postgres psql -U pmp -d pmp -c "select …"` (the options make the session read-only, as on staging) | **no** |
| `ssh pmp-staging settings` | `sudo sed 's/=.*$/=…/' /etc/picklemypaddle/integrations.env` (names, never values) | **no** |

## Who changes server settings in production

**Only you, on the VPS.** The service's settings (keys, ABN, GST date, admin logins) are lines in
`/etc/picklemypaddle/integrations.env` (root, 600). The stack's own settings (which release, whether
orders are open) are in `/opt/picklemypaddle/production/.env`. The procedure is "Applying a change
on the VPS" in [run-sheet 4](run-sheets.md#4-rotate-a-secret-or-change-a-setting). The admin's pages
never edit them, and Claude can't reach them.

**Admin logins.** Who may open the order admin is the `ADMIN_LOGINS` line in that file **and** the
tailnet: add or remove the person in both. The steps are in the same run-sheet. If the admin shows
"The admin is not set up yet", `ADMIN_LOGINS` is empty.

**Where you keep the admin's address.** Production's admin is a tailnet address, written in
[as-built](../docs/as-built.md); keep it in your bookmarks or Apple Passwords. It is not secret by
itself (it needs your Tailscale login), but it isn't advertised.

## A weekly look (five minutes, once orders are on)

1. `update.sh status`: the running release is the one you expect.
2. `sudo systemctl list-timers pmp-production-backup.timer` and `sudo ls -lh /var/backups/picklemypaddle/production`:
   last night's backup exists and has a sensible size.
3. `df -h /` : the disk is not filling (40 GB).
4. The admin's Orders page, **Waiting on you**: nothing stuck, no payment marked **Check payment** and
   no failed emails. The handbook page "When something looks wrong" (admin → ☰ → Documentation)
   says what each means.
5. Monthly: `cd ~/picklemypaddle-infra && git pull && sudo ./production/install.sh` to refresh Caddy
   and apply any merged stack change.

## Before the first production release

The checklist is in the [production runbook](production-ovh-vps.md#before-the-first-release-launch-checklist).
It is also on Jira: SCRUM-11 (launch) is blocked by the stories on it, and SCRUM-133 is the snag
list of things a closed ticket couldn't test before launch.
