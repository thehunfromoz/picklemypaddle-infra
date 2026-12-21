# Working with Claude on PickleMyPaddle

Read this first in every new Claude session. It's the hand-over between sessions: how we
work, what's decided, and what the build session can't do. Detail lives in Jira, the repo
READMEs and `runbooks/`; where every account, server and secret lives is in
[as-built.md](as-built.md); which tests guard what is in [qa-gates.md](qa-gates.md). Keep this
file short and current; update it in the same PR as any change to how we work.

**Where Claude works (SCRUM-92, from 4 Nov 2026):** mainly **Claude Code on Attila's Mac Studio**, in
`~/Projects/picklemypaddle` ([runbooks/claude-code-mac.md](../runbooks/claude-code-mac.md)). There it
has Docker, reaches home-vps1 through `ssh pmp-staging …` only (over the tailnet, so only while
Tailscale is up on the Mac); it merges its own PRs inside an approved batch (see Merging). Cloud
sessions (claude.ai/code) still work for Jira, research and docs, with the limits listed under
"Cloud sessions" below.

## The project

PickleMyPaddle re-grits pickleball paddles in Sydney: **A$60 per paddle, both faces**,
plus return postage. Individuals post paddles in; clubs hand over batches for pickup and earn
10%. Owner: Attila Madarasz.

| Repo (github.com/thehunfromoz) | What |
| --- | --- |
| `picklemypaddle-site` | Astro 7 + Tailwind v4 website (static, served by Caddy) |
| `picklemypaddle-integrations` | TypeScript/Node 22 service (Hono, zod): orders, HubSpot, Stripe |
| `picklemypaddle-agents` | TypeScript/Node 22: helper agents (all parked) |
| `picklemypaddle-infra` | Staging and production stacks, updaters, shared CI workflows, runbooks, this guide |

Jira: https://thehunfromoz.atlassian.net, project **SCRUM**. Statuses below as of 29 Oct 2026; Jira is
the record. Epics:

- **SCRUM-6 platform:** done apart from 20 (production releases), BLOCKED until the first
  production release.
- **SCRUM-7 website:** launch gates 31 (privacy and terms: ABN, postage, lost/damaged; BLOCKED) and
  79 (About photo, measured paddle weight), plus 35 (analytics, needed for launch). 32 (gallery) and
  33 (testimonials, built) are BLOCKED on real re-grits and real customers; 41 is parked.
- **SCRUM-8 orders** (stories 64–75, refined 26 Oct 2026): 64–74 and the review reminder 80 are
  Done (admin over Tailscale, HubSpot mirror and queue signed off by Attila 29–30 Oct), and so is
  retention 75 (staging walk-through of retention and erasure passed 30 Oct). Left in the epic: launch
  gates 63 (discount codes, needs payments) and bug 76 (iPhone photos). Next epic: SCRUM-9 payments
  (Stripe test account first).
- **SCRUM-9 payments** (refined 30 Oct 2026; Sprint 3): 81 pricing/postage/GST → 63 discount
  codes → 82 Stripe → 83 reminder and unpaid lapse → 84 receipts and invoices → 85 clubs and
  batch invoices → 86 ledger → 87 policies and runbooks. Launch gates: 81, 82, 83, 84, 87 and 63.
  Stripe can't reach home-vps1, so staging sees payments through the Checkout return and an
  events poller; the webhook is production only.
- **SCRUM-11 launch:** its "is blocked by" links are the launch checklist.
- SCRUM-10 clubs, SCRUM-12 agents, SCRUM-21 security/privacy.

## How we work

The loop (decided 4 Nov 2026, SCRUM-92): **refine → batch approval → build and merge → staging →
UAT → next batch.**

- **Quiz before building:** every story gets acceptance criteria, tests (named against the rows
  of [qa-gates.md](qa-gates.md)) and a Definition of Done before work starts.
- **Batch approval:** before building, Claude sends Attila a short batch summary: the stories, the
  PRs it expects in each repo, what each changes, its recommendations, and anything touching
  production, security controls or what runs as root on home-vps1 (`staging/pmp-staging`,
  `claude-access.sh`, `install.sh`), flagged. Nothing is built until he approves. Work found
  outside the approved batch goes back to him first.
- **Working agreement (20 and 21 Dec 2026):** inside an approved batch Claude does not ask before: creating
  and editing Jira tickets, links and comments and moving statuses; pushing any branch except `main`;
  researching on the web; merging that batch's PRs once the checks are green, the tests ran and the review
  is done; installing to staging (`ssh pmp-staging install`) after a change under `staging/` merges. **Stays
  Attila's:** UAT sign-off, tags and releases, settings and rulesets, a PR that widens Claude's access
  (the settings, `pmp-staging`, `claude-access.sh`, `install.sh`), anything on production, spending money,
  and anything outside the approved batch. Claude runs `docker`, `gh`, `ssh pmp-staging` and `git push` bare,
  one per call (see [the Mac runbook](../runbooks/claude-code-mac.md#sandbox-configured-16-dec-2026)). Reporting:
  a daily digest (a Jira comment or message at the end of the day), plus a message for a blocker or UAT.
- **Definition of Done (standard):** CI green, with the new tests seen in the counts; **a regression
  test for every acceptance criterion, each seen failing once**; the story's qa-gates row updated;
  deployed to staging with a green `staging/home-vps1` tick; docs and runbooks updated in the same
  PR; and **Attila's UAT**.
- **Test report on every story (decided 4 Nov 2026):** before UAT, Claude posts one comment on the
  story with two parts:
  - **What the automation covers:** a short table listing each acceptance criterion and the unit,
    integration, e2e and staging-smoke tests that cover it (file and test names), the counts from
    the CI run that merged it, and anything deliberately not automated, with the reason.
  - **Suggested UAT:** at most **10 manual checks**, chosen for what automation can't judge well:
    whether the copy and layout read right, real devices and email clients, real-world steps
    (Stripe test cards, Gmail replies), and whether it does what was actually needed. Each has
    steps and an expected result. Further checks are marked **optional**, with why and how much
    they matter.
- **UAT is Attila's sign-off** that what was built is what was needed. When a story is on staging,
  Claude posts an acceptance script on the ticket (what to try, click-paths, what he should see,
  any deviation from what was agreed, which tests ran) and moves it to **QA** (= waiting for UAT).
  Done follows only his OK; a "not quite" goes back to In Progress with his notes. The next batch
  starts after the current one's UAT.
- **Jira statuses (Claude moves tickets).** List the ticket's transitions
  (`getTransitionsForJiraIssue`) before moving it: the ids differ by issue type. **Stories and
  Bugs** (checked 29 Oct 2026, again 4 Nov): To Do 11, In Progress 18, **BLOCKED 3**, **QA 20
  (= waiting for Attila's UAT)**, Done 21, Assessment 23 (parked), CLOSED 2; there is no transition back to BACKLOG. **Tasks** (SCRUM-59 to 61, 22 Oct)
  offer only Begin Work (2) and **Done (3)**, so never reuse ids across types.
  - **In Progress** only while the work is actively going on, including fixing a failed check.
  - **BLOCKED** whenever it is waiting on anything else: Attila (an approval, a manual step, a
    decision, content), another story, the launch, or real customers. Every move to BLOCKED gets
    an "is blocked by" link to what it waits on (the epic, such as SCRUM-11, when no story fits)
    and a comment saying exactly what is needed, from whom, and when. Move it back to In Progress
    when the work resumes.
  - Don't leave a story in MERGE (or another in-between status) once its PR is merged.
  - **QA** once the story is on staging and its acceptance script is posted; it waits there for
    Attila's UAT.
  - **Done** only once the acceptance checks are verified and Attila has given his UAT OK. A loose end that doesn't affect the story's purpose can go to a new linked
    story (as SCRUM-79 did for SCRUM-30) instead of holding it open.
  - Anything that must be finished before go-live "blocks" SCRUM-11.
- **Before marking anything Blocked or Done, verify it** (CI results, commit statuses,
  `version.txt`). Don't assume.
- **Merging (from 4 Nov 2026):** from 5 Nov to 10 Dec Claude Code's auto mode classifier blocked
  `gh pr merge` and Attila merged by hand. **From 11 Dec 2026 Claude merges again** (Attila: "happy for you
  to merge PRs"); if a merge is ever blocked, Claude doesn't get round it but says which PRs are ready.
  Within an approved batch, **Claude merges its own PRs** (squash) when: the required checks are green and the new tests actually ran; the **pr-review-toolkit**
  review (agents that didn't write the code) has checked the diff against the acceptance criteria and
  its findings are fixed or answered on the PR; and the branch is current with `main`. After merging,
  Claude watches `staging/home-vps1` and fixes forward or reverts (by PR, same rules) if it goes
  red. A merge only reaches staging: production changes only when Attila deploys a release.
  **Attila merges** a PR that widens Claude's own access (this guide's merge rule, `pmp-staging`,
  `claude-access.sh`, the rulesets) unless the batch says otherwise. Rulesets enforce PRs and passing
  checks on all repos; **`v*` tags (releases) are Attila's** (tag ruleset, SCRUM-92).
- **Stacked PRs** (a PR whose base is another PR's branch): after the base is squash-merged, retarget the
  next PR to `main` (`gh pr edit <n> --base main`); it then conflicts with the squash. Merge `origin/main`
  into its branch keeping the branch side (`git merge -X ours origin/main`), check
  `git diff origin/main..HEAD` holds only that PR's own change, and push. Don't rebase.
- **Branches:** `scrum-<n>-<short-name>`. Squash noisy work into clean commits before review.
  The session's clones are **shallow**: don't `commit --amend` or squash with
  `reset --soft` onto a shallow boundary (it once produced a parentless commit and an
  unrecoverable PR). Squash on a fresh branch from `origin/main`, and check
  `git rev-parse HEAD^` before force-pushing. After pushing a new branch, set its upstream
  so the stop hook sees it as pushed: the clone only fetches `main`, so first
  `git config --add remote.origin.fetch '+refs/heads/<b>:refs/remotes/origin/<b>'`, then set
  `branch.<b>.remote` and `branch.<b>.merge`.
- **A PR that has fallen behind `main`** can be brought up to date without a local rebase:
  `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/update-branch -f expected_head_sha=<sha>`
  (it adds a merge commit and re-runs the checks; done on site #38, SCRUM-59).
- **Commits** are authored as Attila (the name and email in each clone's git config) and end with the
  session's `Co-Authored-By` / `Claude-Session` lines. PR descriptions end with the
  "Generated with Claude Code" line and the session link.
- **Copy:** Claude drafts, Attila approves on staging. Unknown facts are written
  `[To confirm: …]`; `pnpm check:placeholders` blocks releases while any remain, and
  visitors never see placeholders (sections stay hidden instead).
- **Prompts for a new session (decided 11 Dec 2026):** when Attila asks for a prompt, Claude saves it as a file in
  `~/Projects/picklemypaddle/prompts/`, numbered and named for its work (`02-club-page-photo-hint-cleanup.txt`,
  after `01-complete-documentation.txt`), and says where it is, unless he asks for it not to be saved. The chat
  gets a short summary, not a second copy to paste.
- **Keep token use modest:** check CI once rather than polling in long loops; request only
  the Jira fields needed.
- **A green tick isn't proof.** Check that a test actually ran (annotations, the published
  image, the staging status text). Since 13 Oct this has caught: test steps that never
  failed a job, a smoke image that was never published, and a ribbon that never rendered.
- **Dummy secrets in tests are assembled at runtime** (`['pat', 'ap1', …].join('-')`):
  GitHub push protection rejects a push containing anything shaped like a real key, even a fake.
- **A required new setting breaks infra CI too:** its "Real site image runs behind the gateway"
  job starts the real `:staging` integrations image with its own settings file
  (`.github/workflows/ci.yml`). Add the setting there in the same change (as for
  `EMAIL_ALLOWLIST`, 29 Oct).
- **The stop hook may say a branch is unpushed** when it's pushed but its tracking ref wasn't
  fetched: `git fetch origin <branch>` clears it.

## Models

Set by `"model": "opusplan"` in the workspace `settings.json` (Opus in plan mode, Sonnet otherwise).

- **Plan mode, on Opus:** refinement, quizzing Attila, architecture decisions and the batch summaries.
  Nothing is built in plan mode.
- **Building, on Sonnet:** after Attila approves the batch, Claude leaves plan mode and builds.
- **Subagents** (the pr-review-toolkit reviewers and others) inherit the session's model. Don't set
  `CLAUDE_CODE_SUBAGENT_MODEL`: it would force one model on every subagent whatever the phase.
- `/model` changes it for the session if Attila wants a different one.

## Cloud sessions: what they can't do (GitHub proxy limits)

Claude Code on the Mac has none of these limits except tags and releases (Attila's by rule and
ruleset), repo settings and rulesets (admin only), and bot commands (Dependabot reads who posts
them). In a cloud session, these need Attila, so give him exact click-paths or commands:

- create or delete **tags/releases** (releases: GitHub → Releases → Draft new release);
- change **repo settings / rulesets** (send importable ruleset JSON instead);
- **delete branches**;
- read some Actions/package APIs (artifacts return 403; job logs were readable again on 4 Nov 2026): make CI print failures
  as `::error` annotations, then read them from the check-run annotations API. Job
  conclusions and check-runs are readable;
- post comments that act on a bot, such as `@dependabot recreate` or `@dependabot rebase`:
  comments made through the session's GitHub tool are altered and get a footer appended, so
  the command doesn't work. Give Attila the exact text and the PR; he posts it as its own
  comment;
- run everything locally. As of 22 Oct 2026 the **npm registry is reachable** (pnpm installs,
  and `npm i node@26` into a scratch folder gives a usable Node 26), so lockfiles can be
  created and refreshed in the session with `pnpm install --lockfile-only`; the old
  temporary-workflow trick is no longer needed. But there is **no Docker daemon**, and the
  Playwright browser download and Docker Hub are not reachable, so `check:lighthouse` and the
  image build and Trivy scan run only in CI. **`test:e2e` does run in the session** (found 2 Nov
  2026): the container has a pre-installed Chromium in `/opt/pw-browsers` under an older revision
  number, so link it under the name our Playwright expects (the error names it, e.g. 1248) and
  point Playwright there: `mkdir -p /tmp/pwb && for d in chromium chromium_headless_shell; do ln
  -sfn /opt/pw-browsers/$d-1243 /tmp/pwb/$d-1248; done`, then `PLAYWRIGHT_BROWSERS_PATH=/tmp/pwb
  pnpm exec playwright test`. Worth doing before pushing: the site's e2e can't run in CI while
  its rules parity test fails (an integrations change not yet merged). Lint, `check`,
  `test:unit`, build, `check:secrets` and `check:links` do run in the session (site CI uses
  Node 26; a session on Node 22 is close enough for these);
- create PRs with `gh pr create` (no GraphQL): use
  `gh api repos/<owner>/<repo>/pulls -f title=… -f head=… -f base=main -F body=@file`.

Nothing on Attila's LAN can be reached from a cloud session: home-vps1 results come back through
GitHub commit statuses, or Attila pastes command output. **From the Mac, Claude runs
`ssh pmp-staging <command>`** (status, logs, update, retry, smoke, install from `main`, CLIs,
read-only SQL, setting names), listed in the [staging runbook](../runbooks/staging-home-server.md#claude-codes-access-scrum-92).
Anything else on home-vps1 (secrets, Tailscale, other apps) is still Attila's.

## CI and releases

- All repos call the shared workflows here (`.github/workflows/`): `node-checks.yml`,
  `secret-scan.yml`, `image.yml`, `release.yml`. Callers pin `@main`. Changes here are
  tested from a branch ref first.
- Required checks: site/integrations `checks / Checks`, `secrets / Secret scan`,
  `image / Image`; agents `checks / Checks`, `secrets / Secret scan`; infra its own job
  names plus `Lint GitHub workflows` and `secrets / Secret scan`. **Renaming a job
  changes its check name**, so new ruleset files are needed, merged in the right order.
- Merge to `main` publishes `ghcr.io/thehunfromoz/<repo>:staging` and `:<sha>` (site also
  `picklemypaddle-site-smoke:<sha>`). A `vX.Y.Z` release re-tags without rebuilding. The
  publish step fails unless every image is readable back from GHCR. All three GHCR
  packages are public (home-vps1 pulls anonymously).
- **Multi-platform images (SCRUM-107).** `image.yml` takes `platforms` (default `linux/amd64`, so a
  caller that doesn't opt in sees no change). With `linux/amd64,linux/arm64`: the amd64 image is
  still the one the container test runs against; Trivy scans it and, before anything is pushed, the
  arm64 variant too (built with the same arguments, exported as a docker archive, which Trivy's `--input` reads; BuildKit's OCI tarball it can't; SCRUM-110); every platform is also built on
  every run (pull requests too, nothing pushed); a merge to `main` publishes the main and extra
  images as multi-platform images (extras first) and fails unless each platform reads back from
  GHCR. Every extra image needs a `local-tag=Dockerfile` line in `extra-image-builds` (context is the
  repo root); build arguments that aren't fixed come from `extra-build-args-script`, which prints
  `<local-tag> ARG=value` lines. Extras are rebuilt from their Dockerfile for the published
  platforms. Release re-tagging (`imagetools create`) already copes with multi-platform images.
  Pruning (SCRUM-110) deletes SHA-only versions beyond the newest 20, except one that `:staging` or a
  release lists (a release re-tag of a single-platform image is an index around the commit's own
  version: `v0.1.0` lost its image that way), then untagged versions that no remaining tagged image
  lists and that are over 24 hours old; if any tagged image can't be read it deletes nothing of that package. `prune-dry-run: true` on a
  caller runs it on a pull request, deleting nothing (how to test a prune change from a branch ref).
  Tests: `tests/image_multiarch_test.py`, which runs the workflow's own shell and Python against a
  fake `docker` and `gh`.
- Shared steps that pipe through `tee` must `set -o pipefail` (fixed 13 Oct; before that, test
  failures never failed a job). Failures surface as `::error` annotations. In infra CI the
  site smoke suite (`EXPECT_STAGING=1`, through the gateway) annotates its failing tests,
  which is the quickest way to see why home-vps1 rolled back.
- **Site `.trivyignore` expires 31 Mar 2027** (SCRUM-38, SCRUM-60; extended week by week to 16 Nov, renewed on 3 Dec;
  on 11 Dec Attila accepted all five while the site runs on staging only, to be decided **before the first production
  release**, SCRUM-20). It accepts the HIGH findings in the `caddy:2-alpine` base image: `CVE-2026-78661`,
  `CVE-2026-107494`, `CVE-2026-124709`, `CVE-2026-140044` (2 Dec scan) and `CVE-2026-116591` (klauspost/compress
  1.20.1, 11 Dec scan). Remove it once a Caddy image that scans clean is out (or Caddy is built in the site
  Dockerfile); a production release before 31 Mar 2027 reviews it with Attila first.
  The site's `caddy-base-check.yml` scans the base image every Monday 08:30 Sydney time
  (without the ignore file) and leaves a `caddy-base-clean` or `caddy-base-vulnerable`
  annotation on the run; when it says clean, delete the `.trivyignore` block and that workflow
  together. A weekly scheduled task watches for this and prepares the removal. Once that is
  done, delete this bullet and the matching row in `as-built.md`.
- **Dependabot and the 3-day gate (site, SCRUM-59).** The npm updater runs pnpm with a
  3-day release-age gate over **every entry in `pnpm-lock.yaml`**, not just the version it is
  bumping. If the lockfile pins anything published in the last 3 days, every run fails with
  `ERR_PNPM_NO_MATCHING_VERSION` (and the PRs show "can't resolve your JavaScript dependency
  files") until that version is 3 days old. This happened 21 to 22 Oct 2026 after the lockfile
  was regenerated for `lighthouse`. Our own installs had no gate, so CI stayed green and the
  problem was invisible there. The site's `pnpm-workspace.yaml` therefore sets
  `minimumReleaseAge: 4320` (3 days), so a regenerated lockfile always passes. To use a newer
  release sooner, add the package to `minimumReleaseAgeExclude`, knowing Dependabot can fail
  for up to 3 days. If it does fail: find the lockfile entries inside the 3-day window by
  comparing them with registry publish times, and move them to older versions the dependency
  ranges allow (temporary `overrides`, regenerate, then remove the overrides), as in site PR
  #38. Where Dependabot's 3-day default comes from is not confirmed. Attila checks the result
  under Insights → Dependency graph → Dependabot → **Check for updates**. Dependabot rebases
  its own PRs when `main` moves, so don't edit its branches; a PR that conflicts after a
  sibling merges fixes itself within a minute or two.

## Staging (home-vps1, Ubuntu)

- http://home-vps1:8088: the gateway routes `/api/*` to integrations, everything else to
  the site. `/version.txt` shows the live site commit.
- **The old-CPU check is retired (SCRUM-110, 11 Dec 2026).** The retired home-server's CPU predated
  x86-64-v2 (sharp crashed there on 26 Oct 2026, SCRUM-66, hence Alpine's libvips tools), so
  integrations' container test ran the image under QEMU `-cpu Penryn`. home-server's stack is stopped,
  home-vps1 is arm64 and the VPS is a current amd64 CPU, so the test and its row are gone. New native
  dependencies still need checking on amd64 and arm64.
- **Blog editor (SCRUM-34):** Keystatic, staging only, Tailscale only:
  `https://home-vps1.tail8bc7ae.ts.net:8444/keystatic` → Tailscale Serve → the gateway's
  second listener (`:8081`, published on `127.0.0.1:8101` only) → `editor:4321`. The LAN
  listener 404s `/keystatic*` and `/api/keystatic*`. Its image (`picklemypaddle-site-editor`)
  is built from the site's `Dockerfile.editor` + `astro.editor.config.mjs`; the public build
  (`astro.config.mjs`) and the production stack never include it, and CI checks both. Posts
  are saved on `blog/…` branches and published by PR. Its GitHub status is
  `staging/home-vps1/editor` (a service's `com.picklemypaddle.status-context` label), so it
  never overwrites the site's `staging/home-vps1`. Shared `image.yml` publishes it through
  `staging-extra-images` (`:<sha>` and `:staging`). If the tailnet name or port 8444 changes,
  the GitHub App callback URL, `EDITOR_HOST`/`EDITOR_PORT` in `Dockerfile.editor` and the
  staging `.env` must change together.
- A pull-based updater (systemd timer, 2 min) deploys, health-checks, runs the smoke tests
  and rolls back on failure. It posts the result as a `staging/home-vps1` commit status.
  Full detail is in `runbooks/staging-home-server.md`.
- **Order database (SCRUM-64):** Postgres 18 on an internal network only integrations joins,
  started by the updater before any update (labelled `com.picklemypaddle.dependency`), backed up
  nightly. Its password is made once by `install.sh`; never regenerate it while the volume exists.
- **Order smoke test (SCRUM-68):** after each site deploy the smoke suite places a real 1-paddle
  order from `smoke+<run>@example.com` and expects a `PMP-` reference with `test: true`. Outside
  production `@example.com` orders are deleted after 24 h. Staging allows 60 orders per IP per
  hour (everything arrives from the Docker bridge address); production keeps 5 and the service
  refuses to start with a relaxed limit.
- Changes to `staging/` take effect only after `git pull && sudo ./staging/install.sh` on
  home-vps1 (`--check` warns when the installed files are stale). `install.sh` restarts the
  gateway before the first update: a running gateway keeps its old Caddyfile until it is
  recreated. Hand-run compose commands need `-f compose.staging.yml` from
  `/opt/picklemypaddle/staging`.
- A build that failed its checks is remembered as known-bad and not retried. To retry:
  `sudo rm -f /var/lib/pmp-staging/site.known-bad && sudo systemctl start
  pmp-staging-update.service` (the smoke run takes about 6 min).
- **Ubuntu 26.04's `sudo` is sudo-rs:** it rejects many sudoers `Defaults` options (`requiretty`,
  `log_allowed`, …), so keep sudoers files minimal and check them with `visudo -cf` (found by infra CI,
  4 Nov 2026).
- **Claude's access (SCRUM-92):** user `pmp-claude`, key forced to `pmp-staging` and locked to the Mac's
  tailnet address, one sudo rule; `install.sh --claude-access [<key-file> <address>]` /
  `--claude-access-off`; every call in `journalctl -t pmp-staging`.
- Secrets live only on home-vps1 (root, 600): `/etc/picklemypaddle/github-status.token`
  and `/etc/picklemypaddle/integrations.env` (test-mode keys only).
- **NSW public holidays (SCRUM-73)** live in integrations `src/orders/holidays.ts` (nsw.gov.au,
  two years ahead). Its coverage test fails once they don't reach 12 months ahead: add the next
  year then, not by guessing.
- **Order admin (SCRUM-71/72):** `https://home-vps1.tail8bc7ae.ts.net:8445/admin` (tailnet only)
  → Tailscale Serve → the gateway's third listener (`:8082`, published on `127.0.0.1:8100` only) →
  `integrations-admin:8081` over the internal `pmp-staging-admin` network. The LAN listener 404s
  `/admin*`. integrations believes `Tailscale-User-Login` only from the gateway on that network and
  lets in only `ADMIN_LOGINS` (root-only secrets file; `install.sh --set-admin-logins`). Production:
  `https://pmp-prod.tail8bc7ae.ts.net/admin` (Serve on the tailnet's 443 → `127.0.0.1:8100`),
  503 until orders are on. In tests and CI, fake the identity headers on the loopback listener
  (`tests/helpers/admin.ts`, `tests/e2e/server.ts`).
- **Tailscale (SCRUM-38):** staging is also at `https://home-vps1.tail8bc7ae.ts.net:8443`
  (tailnet only, never Funnel), via `install.sh --tailscale` / `--tailscale-off`. Port 443
  on that name serves another app (`localhost:3000`): never touch it. CORS origins are
  `STAGING_SITE_ORIGINS` (comma-separated); `STAGING_PUBLIC_URL` is only the status link.
- **Staging-only behaviour lives in the gateway:** noindex, `robots.txt`, and `/env.css`,
  which reveals the site's `[data-env="staging-only"]` elements (Preview ribbon, test-order
  notice). The image is identical for production, so never bake staging behaviour into the
  build. Smoke runs through the gateway set `EXPECT_STAGING=1`. Staging CSS in `/env.css`
  must sit in `@layer base`: Tailwind v4 hides `[hidden]` with a layered `!important` rule,
  which beats any unlayered rule. In the Caddyfile, `respond` treats a first argument starting
  with `@` or `/` as a matcher, so use `respond * "…" 200`.

**Testing the integrations service in the session:** `pnpm test` runs on PGlite (Postgres in
WebAssembly). To run the built `dist/server.js` or the suite through the real `pg` driver, start
PGlite's wire-protocol server from a scratch folder (`npm i @electric-sql/pglite
@electric-sql/pglite-socket`, then its `dist/scripts/server.js -p 5544 -m 8`) and point
`DATABASE_URL`/`TEST_DATABASE_URL` at `postgres://postgres:x@127.0.0.1:5544/postgres`. A Caddy binary
from GitHub releases runs here too, so gateway configs can be validated and exercised locally.
The shared order rules live in integrations `src/orders/rules.ts`; the site's
`src/lib/order-rules.ts` is a byte-identical copy that its tests compare with integrations `main`.

## Production (OVH VPS-1, Sydney; SCRUM-19)

- **On the tailnet** as `pmp-prod` (`tag:pmp-prod`, key expiry off, no Tailscale SSH; SCRUM-71). The
  tailnet policy lets Attila's devices reach it on TCP 443 only, and nothing reach out from it.

- https://www.picklemypaddle.com (the bare domain redirects to it). A Caddy gateway with automatic
  HTTPS in front of the site. Integrations and Postgres are defined but **orders are off**: they sit
  in the `orders` profile and the gateway answers `/api/*` with 503 until `PMP_ORDERS=open`
  (production runbook, "Switching orders on"; only after SCRUM-8, SCRUM-21 and SCRUM-75). Stack in `production/`, detail in
  `runbooks/production-ovh-vps.md`. Cloudflare DNS is **DNS only** (not proxied) so Caddy can get
  its certificates.
- **Nothing deploys itself.** Attila runs `sudo /opt/picklemypaddle/production/update.sh deploy
  vX.Y.Z` on the VPS; it shows the change, asks, health-checks, checks the live site and rolls back
  on failure. Production runs release tags (`vX.Y.Z`) only, never `:staging`. A release is a GitHub
  Release on the site repo (Attila publishes it; the session can't create tags).
- **One gateway, several websites.** The Caddy gateway serves every site on the VPS: one file each in
  `production/gateway/sites/`, each site its own Compose project and private network (Attila plans a
  consulting/showcase site, possibly a third; not AdventureLog, which gets its own VM next year). Steps: "Adding another website" in the production runbook. Static or light sites only
  (2 vCores, 4 GB). This repo may be split or renamed once the consulting site is built.
- The VPS can't be reached from the session: Attila pastes command output, as for staging.
- Production-only behaviour lives in `production/`; the site image is the same one staging runs.
  The site image bakes in `SITE_URL`, so it is built with the production address (site PR #31);
  releases must be cut from a commit that includes it. `update.sh` refuses (and rolls back) any
  release whose pages still name `home-vps1`.
- Secrets (when integrations arrive) go in `/etc/picklemypaddle/integrations.env` on the VPS (root,
  600), live keys only, same pattern as staging.

## Decisions worth knowing

- Payment after photo assessment; private status links, no customer accounts.
- Clubs keep their members' details; they pay by PayID, card (our invoice + Checkout) or cash on delivery.

### Payments (SCRUM-82, decided 30 Oct and 2 Nov 2026)

- Pay now on the private status page (Accepted only) → `POST /api/orders/pay` → a fresh Stripe
  Checkout Session for the total saved at Accept. Emails never carry Stripe links. A coded order
  has a net re-grit line (e.g. A$0 for a launch code) plus return postage; no Stripe coupons.
- Paid comes from the Checkout return (`/order/paid` → `POST /api/orders/paid`), the events poller
  (every 2 min) or, in production only, the webhook; one idempotent handler, payment row and Paid
  in one transaction. Wrong amounts and payments for orders no longer Accepted are flagged in
  admin, never applied. Refunds: in the Stripe dashboard; `charge.refunded` is recorded.
- **Receipts (SCRUM-84, decided 30 Oct and 3 Nov 2026):** our own numbered documents, one
  sequence `PMP-INV-0001` for receipts and club invoices, `PMP-CN-0001` for credit notes; numbers
  never skipped or reused. Each is a frozen snapshot (canonical JSON + SHA-256, a database trigger
  refuses edits); a mistake or refund is a credit note ("Adjustment note" if it adjusts a tax
  invoice; the accountant confirms the format). Wording by issue date: "Invoice" / "No GST has been
  charged" before `GST_REGISTERED_FROM`, "Tax invoice" with ABN and GST after. Seller name is the
  `BUSINESS_NAME` setting, PickleMyPaddle (registered with ASIC alongside the ABN). Buyer's name
  only, never address or email. The receipt is issued at Paid with the "Payment received" email
  (where to post); every refund issues a credit note and the "Refund issued" email (5 to 10
  business days); a full refund moves the order to Refunded (HubSpot stage "Refunded"). The
  printable page is `/order/document?n=…#<status token>` (browser print, no PDF engine), and the
  admin has Documents. Kept for the paid-order 5 years; erasure leaves documents as issued.
- **Unpaid (SCRUM-83):** one reminder on day 14 after Accept, Accepted → Lapsed on day 30 (Sydney
  dates; open sessions expired, code use released). A payment that arrives for a Lapsed or
  Withdrawn order is flagged (badge, `alert_payment` email), never applied; Attila **reinstates** it
  (admin, with a note; decided 2 Nov: Lapsed and Withdrawn) or refunds in Stripe.
- **Payments paperwork (SCRUM-87, decided 11 Dec 2026):** we never create a Stripe customer (a test
  guards both Checkout Sessions), so erasure has nothing to delete at Stripe. The GST sentence is never
  typed into site copy: it is the service's `priceNote` (what `/api/pricing` says), copied into the site,
  parity-tested and switched on the GST date in the browser (not fetched per view: orders are off in
  production). A testimonial from a launch code is marked `incentive: "launch-free-regrit"` and gets a
  footnote; the review form and emails never mention a reward.
- **Ledger (SCRUM-86, decided 14 Dec 2026):** cash basis; entries are never edited, only reversed, dated
  the day of the reversal. Automatic entries are derived from the payment records, so money code doesn't
  know the ledger exists. No personal names (order reference or club name), so erasure leaves it; kept at
  least 5 years, and the privacy policy says so. Files: `ledger`, `summary` and `payouts` CSVs per
  financial year (columns in integrations README). The accountant confirmed the treatment of card
  sales, fees and categories, the issue-date rule and the adjustment-note wording (reported by Attila,
  20 Dec 2026; no written verdict). If it changes once we are live, we deal with it then. Still open:
  GST on Stripe's fee, and the ABN items (SCRUM-91).
- Keys are **restricted**: Checkout Sessions Write; PaymentIntents, Charges, Balance, Events Read.
  Staging's is set with `install.sh --set-stripe-key` (never pasted into a chat). In tests Stripe is
  faked at the HTTP boundary (integrations `tests/helpers/fake-stripe.ts`); the admin e2e pays
  through it.
- Return postage is charged separately; not GST-registered (ABN before launch).
- **Prices, postage and GST (SCRUM-81, decided 30 Oct 2026):** A$60 a paddle, and from
  `GST_REGISTERED_FROM` it *includes* GST. Each order and document saves its terms when it is
  issued (the issue date decides), so nothing issued earlier changes. Return postage is worked out
  from size and weight (integrations `src/pricing/`, Australia Post Parcel Post from Sydney, a new
  dated table each July), and Attila can override it at Accept with a reason. **For launch (decided
  2 Nov 2026): actual weight, not cubic; packaging absorbed for a single paddle and charged at cost
  from two paddles** (1 paddle A$11.70, 2 A$18.00, 3–9 A$23.75, 10 A$27.95). Revisit after launch.
- Turnaround: usually back in the post within 10 business days of arrival (the default, one
  setting: integrations `TURNAROUND_BUSINESS_DAYS`; the site keeps a copy that a test compares).
  Attila sets another number, 1 to 65, when he accepts an order or a club request, and it can't
  change once queued (SCRUM-105). Public copy says "usually"; the email that accepts says the
  number. Order reply within 1 business day.
- Re-gritted paddles are not legal for sanctioned tournaments; say so near pricing.
- Brand C3b: court blue `#4565A6`, court green `#78A472` (green text `#3F6B3E`), ink
  `#1E2E52`, background `#FBFAF6`; Sora + Work Sans (self-hosted); strict CSP, no inline
  scripts or third-party origins.
- Website choices: self-hosted Umami analytics; gallery from Attila's own re-grits (shown
  from 3 pairs); testimonials with permission (shown from 3); Keystatic on staging behind
  Tailscale, with posts in `src/content/blog/<lang>/` (English at `/blog/<slug>`, other
  languages at `/<lang>/blog/<slug>`; languages listed in the site's `src/config/i18n.ts`).
- Agents draft and Attila approves; nothing is sent or paid automatically.

### Orders (SCRUM-8, decided 26 Oct 2026; detail in SCRUM-64 to 75)

- **Order of record:** the integrations service's own **PostgreSQL**, one Postgres per app (each
  Compose project its own; Umami v3 needs Postgres too). Photos are files on a private volume,
  never in the database or behind a public URL. Backups are nightly `pg_dump` plus a photo copy,
  kept **30 days** at most (off-site target: SCRUM-44).
- **Admin is the master**, reachable only over Tailscale (the VPS joins the tailnet; Tailscale
  Serve plus a `Tailscale-User-Login` check; never Funnel). **HubSpot is a one-way mirror**:
  contact (no street address) and one deal per order, stage = status; edits made in HubSpot are
  overwritten. Test portal only until near go-live; the production portal must be in the
  Australian region (the privacy policy says so).
- **Statuses:** Submitted → Questions → Accepted → Paid → In queue → Re-gritted → Posted back →
  Completed, plus Rejected, Withdrawn, Lapsed and Refunded (SCRUM-84: set by Stripe when a paid
  order is refunded in full; a partial refund keeps the status). Paid is set by Stripe only (SCRUM-82 removed
  staging's "Mark paid (test)"; staging pays with Stripe test cards). Completed is automatic 10 days after Posted back; Lapsed after
  30 days stalled in Questions (unpaid lapse: SCRUM-9).
- **Emails** (Resend) at key moments only: Submitted, Accepted, Payment received (with the
  receipt), In queue, Posted back, Rejected, and Refund issued (each refund, with its credit note).
  From sales@, Reply-To info@; questions to customers go by hand from info@. Attila's alert has
  the reference and admin link only. Outside production: `[TEST]` subjects and an allow-list of
  Attila's addresses (everything else suppressed). Built (SCRUM-69) as an outbox: queued with the
  change, sent by a worker, retried; rendered at send time with a token minted per send (no token
  at rest). Production won't start while a template has `[To confirm: …]`.
- **Status changes** go through integrations `src/orders/transitions.ts` (built 28 Oct with
  SCRUM-69; the admin UI is SCRUM-72), which also queues the email and, with SCRUM-74, the CRM sync.
- **Testimonials (decided 28 Oct):** the Posted back email links to a short review form on the
  private status page (text, first name and suburb pre-filled, a permission checkbox), stored with
  the permission; Attila adds approved ones to the site by PR. No separate later email for now;
  revisit after go-live.
- **Status page:** minimal (no name, address, phone, email or photos); token in the URL
  fragment, stored hashed; expires 90 days after Completed (30 days after Rejected or Lapsed).
  "Email me my links" never reveals whether an address is known. References look like
  `PMP-7K3QX`. "Back in the post by" = arrival + 10 NSW business days, plus queue position.
- **Photos:** resized to 2560 px in the browser; HEIC left to iOS (not accepted); re-encoded
  with all metadata stripped on the server; 10 MB per photo, 60 MB per request.
- **Abuse:** honeypot, 3-second minimum fill time, 5 orders per IP per hour and 3 per email per
  day (configurable per environment; production never relaxed for tests). No third-party
  CAPTCHA (CSP). Lookups on the private status and receipt pages: 120 per IP per hour, one count for
  both, unknown tokens included (SCRUM-128, `STATUS_LIMIT_PER_IP_HOUR`); a 429 there says the link is fine.
- **Retention (SCRUM-75, built 30 Oct):** a daily job in integrations (`src/orders/retention.ts`),
  with a 14-day heads-up and per-order extensions in admin (Retention page). Photos: 12 months
  after Completed. Rejected, Withdrawn and Lapsed orders never paid: deleted 12 months later.
  Paid orders: 5 years after their end status (ATO: from the later of record made or transaction
  completed). Smoke orders 24 h; Attila's TEST orders follow the real rules. Erasure on request
  (admin) keeps only the tax minimum for paid orders and GDPR-deletes the HubSpot contact.
  Gmail, Resend (30-day log) and backups: `runbooks/deletion.md`. Test-only `backdate-order.js`
  shows a rule on staging.
- **Clubs** (batch tracking) are in SCRUM-10, not SCRUM-8.

### Club programme (SCRUM-10; decided 5 to 11 Nov 2026)

- **Pickup or post:** a club's venue postcode sets its default (inside the launch area: local
  pickup; outside: post). Attila's per-club **Method override IS the pickup flag**: no other flag.
  The area is the smaller launch list, owned by the site repo; copy and code name suburbs only,
  never a drive-time starting point, home suburb or address.
- **A sent agreement version is never edited** (a hash is stored at first send; a test pins
  v0.3's). Changes go in a new version. On 11 Nov 2026 v0.3's text was edited after it had gone to
  a staging test club and was restored: don't repeat it. Current: v0.5, an unapproved draft;
  production sends none until Attila approves a version with no `[To confirm]` items.
- **Artwork (SCRUM-104):** the black grit hides logos and artwork. Third required order tick-box
  (`artwork_ack_at`), FAQ, Terms, Pricing note, Clubs page "What to tell your members", agreement
  clause 2.5.
- **Returning a batch emails the club** (`club_returned`: date, tracking number if posted).
- **Turnaround at Accept (SCRUM-105):** orders and club requests use the same logic, 1 to 65
  business days, or reject with a reason; no change once in the queue; the agreement (clause 2.2)
  states the usual 10 and Attila's right to change it per batch; the club is always told the number.
- **Club link (SCRUM-95, built 7 Dec; refined 7 Dec, Jira comment 10259):** one private link per club
  (`/club#<token>`), no login: batches with their expected return (each batch's turnaround, set when
  it's recorded), invoices with Pay by card. Admin Send (earlier links keep working) and Replace
  (revokes them all); the welcome on recording the "I agree"; "Email me my club link" to the billing
  and enquiry contacts. Logged: sent, replaced, requested, welcome (club and time only). Tags with
  SCRUM-97, upcoming pickups with SCRUM-96.
- **Club admin follow-ups (SCRUM-111, decided 8 Dec from SCRUM-95's UAT):** the Clubs list shows each
  club's accepted agreement version and date, and a newer version sent with no reply; no time limit is
  coded (Attila makes a silent club Inactive when he judges). "Send latest agreement" to ticked Active or
  Agreement sent clubs (an "All clubs" box, all unticked on load); status doesn't change. Recording a
  batch emails the club's contacts a pickup/received note with the club link (their receipt). A paid
  invoice shows "Thank you for your business." instead of how to pay. Admin links in a ☰ menu; the admin
  CSP allows `script-src 'self'` for that one box. "Email me my club link" is counted per day and outcome
  (counts only, never an address), last 14 days on the Clubs page. Same counters for the order form's
  lookup: SCRUM-112, not refined.
- **From SCRUM-116's UAT (decided 10 Dec 2026):** a later adjustment note lists the earlier ones on the invoice
  and the total credited (frozen; a note's link also opens those); batch rows show invoiced, written off,
  charged, paid and owing with a Disputed link; an invoice written off in full with nothing paid reads
  "Settled"; money owing only because of a refund makes the batch page ask "write off the refunded A$x" or
  "the club owes this again" (kept per refund). The admin club page rework, a Club Change Log and the enquiry
  in HubSpot are SCRUM-125. The admin handbook (SCRUM-121) must explain payments, refunds and write-offs.
- **Batch of 10 Dec 2026 (SCRUM-124, 128, 130, 99, 76).** Admin tables share one pattern
  (`src/admin/table.ts`): a scroll box, a pager and Rows (3, 10, 25, 50, 100) at the foot, everything in the
  URL; Orders, the club page and Documents use it (Documents: 25 a page, a date range, a Buyer column, paged in
  the database, no cap). A club's two contacts are emailed when it asks for a pickup or announces a posted box
  (no link, token or note in it), and a changed billing or enquiry email offers to Replace the club link (never
  automatic); "replace when the committee changes, and yearly" belongs in the admin handbook (SCRUM-121), not
  the agreement (a new version needs approval). An order email's status token is kept after a temporary send
  failure. SCRUM-76 (iPhone photos) was not reproduced; the check is Attila's iPhone.
- **Follow-ups from SCRUM-111's UAT (SCRUM-113/114/115, decided 8 Dec).** The admin Orders page lists
  orders and club batches in one table (Individuals and Clubs boxes; a batch counts under the closest
  order status; sortable columns, 10/25/50/100 rows a page, search by reference or name). The "Email me
  my club link" counters sit behind one line; each day links to a log of its newest 20 requests with
  the address typed (14 days, no IP; the privacy page says so). Return postage: we pay it when at least
  2 paddles in a posted batch are re-gritted; with fewer, the club pays unless it put a prepaid return
  label in the box (agreement 0.6, 5.3A; clubs still on 0.5 keep free return postage). A refunded batch
  showing as Paid on Open batches is checked in SCRUM-101.
- **Club requests (SCRUM-96; approved 11 Nov, refined 7 Dec in comment 10260, not yet built).** Request form: pickup (count, days and times) or
  "I've posted a box" (count, tracking, date, creates a batch). Pickup is blocked outside the
  area with a note to email us if just outside, and only for clubs whose Method is local. No
  recurring pickups for now. Attila accepts or rejects a request in admin using SCRUM-105's field;
  the club is emailed either way and the page shows the expected return date. His alert carries a
  reference and admin link only.

### Discount codes (SCRUM-63, decided 30 Oct and 2 Nov 2026)

- Managed in admin (**Discount codes**), one form (redesigned 3 Nov 2026): a prefix (1 to 20
  letters and digits) and either **one per person** (1 to 100 codes `PREFIX-XXXXXXXX`, one use each,
  once per email) or **shared** (exactly the prefix, its own total uses), either with any benefit.
  The launch offer is 10 one-per-person codes; customers still pay return postage through Stripe.
  Shared codes (e.g. `SPRING10`) are for marketing campaigns. The list filters by prefix and state. Free re-grit for up to N paddles, A$x off or x% off the
  re-grit; **never postage**, direct orders only, not tied to a testimonial (launch-offer
  testimonials get a footnote, SCRUM-87).
- Checked by integrations (`POST /api/discount-codes/check`, rate-limited per IP, one refusal
  message, logged by reason only). Reserved at submit, consumed at Paid, released on Rejected,
  Withdrawn or Lapsed; what the code gives is saved on the order at submit and fixed at Accept.
- 63's DoD covers the confirmation, admin, Accepted email, status page and HubSpot; paying a coded
  order with a Stripe test card is in SCRUM-82's DoD, the code on the receipt in SCRUM-84's.
