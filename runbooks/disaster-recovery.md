# Disaster recovery plan

Jira: SCRUM-44. For when something has gone badly wrong and you are on your own. It says what to
do first, which [run-sheet](run-sheets.md) to follow and what to tell people. Read "The first
fifteen minutes" now, once, so it is familiar on the day.

**This plan has never been drilled** (decided 20 Dec 2026: the rebuild, the restores and an
off-site backup copy are deliberately left until needed; SCRUM-135 is the story to do them). Every
step comes from runbooks used to build the system, and the scripts are tested in CI, but no one has
followed this plan end to end on a real server. Treat the times below as **proposed, not measured**,
and fix this document as you find gaps.

**This repo is public.** The plan names where things are kept, never the secrets themselves.

## The first fifteen minutes (any incident)

1. **Write down the time and what you saw.** Paper or a note on your phone. You will want it later.
2. **Stop it getting worse.** If orders or payments may be affected, close them: on the VPS set
   `PMP_ORDERS=closed` in `/opt/picklemypaddle/production/.env` and run
   `sudo ./production/install.sh` from `~/picklemypaddle-infra`. The order form then says orders open
   soon, and the website stays up ([production runbook](production-ovh-vps.md#switching-orders-off-again)).
   If you can't reach the VPS (no key, locked out, or you think it is compromised), the site may
   still be up and taking orders. Stop them without it: in Stripe, delete the live restricted key (so
   checkout fails; sheet 4 makes a new one later), and stop the VPS from OVH's customer panel
   [To confirm at the first drill: the stop and rescue-mode buttons there].
3. **Don't delete anything.** Logs, files, even a corrupted database are evidence and may be the
   only copy. Copy before you change.
4. **Pick the scenario below** and follow its steps. If more than one fits, do the one that can
   cost money or customers' data first (a leaked secret, then a compromised server).
5. **Tell people when you know enough.** Customers with open orders, a club mid-batch: a short honest
   email from `info@` with what happens next. Don't speculate about the cause.

## Targets (proposed, not measured)

| What | Target | Why that number |
| --- | --- | --- |
| The public website back after losing the VPS | **4 hours**, working OVH and Cloudflare accounts and no data to restore | Build (sheet 1) is hours; most of it is waiting for DNS and certificates |
| Orders back after losing the VPS | **1 day** | Adds restoring the database (sheet 6) and the secrets |
| Data you can lose (the newest orders) | **Up to 24 hours** | The backup runs nightly at 02:30 Sydney time; paid orders can be rebuilt in part from Stripe, HubSpot and the alert emails |
| A bad release undone | **15 minutes** | `update.sh rollback` |
| A leaked key replaced | **1 hour** | Sheet 4 |

Orders are **off** in production today, so the order data and payments parts only matter from the
day they are switched on. The website alone has no customer data.

## Scenarios

### The VPS is lost, down or compromised

**Detect:** the site doesn't load or shows the "temporarily unavailable" page for more than a few
minutes (`curl -sI https://www.picklemypaddle.com`); OVH emails about the server; SSH refuses you; or
something on the server you didn't do (unknown users, processes, files; Stripe or Resend activity
you don't recognise).

**Do first:** if you suspect a compromise, treat **every secret on the server as leaked** (the file
`/etc/picklemypaddle/integrations.env` holds the live Stripe key and webhook secret, Resend and
HubSpot keys, the database address): go to "A secret has leaked" and rotate them from the services'
own dashboards *before* anything else. Close orders. Don't log in to the server to investigate
unless you must: OVH's rescue mode boots a separate system so the suspect one isn't running.
[To confirm at the first drill: how to reach rescue mode, and whether you can mount the disk
read-only.]

**Recover:** [sheet 1](run-sheets.md#1-build-a-new-vps-from-scratch) builds a new server. Then restore
data with [sheet 6](run-sheets.md#6-back-up-and-restore-the-order-data), and **choose the backup
carefully**: the nightly backups sit on the same server, so after a compromise they may be tainted;
OVH's snapshot from before the first sign of trouble is the safer source. After a compromise, don't
restore the old server's *files* (configuration, scripts): rebuild from this repo, restore only the
database and photos.

**Contact:** OVH support (a ticket from the customer panel) for a dead or unreachable server.
[To confirm: OVH's support route and plan level for the VPS.]

**Target:** website 4 hours, orders 1 day.

**Afterwards:** write what happened in a Jira ticket; check Stripe's dashboard for payments and API
requests you didn't expect; decide whether customers must be told (see the privacy note under "A
secret has leaked").

### A secret has leaked

**Detect:** a key pasted in the wrong place or found in a repo; a provider's leak alert email;
Stripe, Resend or HubSpot activity you don't recognise.

**Target:** the key replaced within 1 hour.

**Do:** **Rotate first, investigate second** ([sheet 4](run-sheets.md#4-rotate-a-secret-or-change-a-setting)).
What each one lets a stranger do:

| Secret | A stranger can | First action |
| --- | --- | --- |
| Resend API key | Send email as `sales@picklemypaddle.com` to anyone (the DMARC policy only monitors for now) | Delete the key in Resend; check its logs for mail you didn't send |
| Stripe restricted key | Open Checkout Sessions and read payments and balance. Not move money out or refund (the key has no permission for it) | Delete it, make a new one; read Stripe's recent API logs |
| Stripe webhook secret | Send forged "paid" events that mark orders Paid | Roll it; then check the admin for payments flagged **Check payment** and compare Paid orders with Stripe's payments |
| HubSpot service key | Read and change contacts, companies and deals (customer names and emails, never street addresses or photos) | Rotate it; assess a data breach (below) |
| Order database password | Nothing alone: the database is on an internal network only the service joins. Serious only with server access | Treat as a compromised server if they have it |
| The VPS SSH key (or its passphrase) | Root-equivalent access to the server if `ubuntu` has passwordless sudo [To confirm: SCRUM-55] | Treat as a compromised VPS (above) |
| GitHub commit-status token (staging) | Write commit statuses on two repos | Replace it (sheet 4) |
| Claude's GitHub login | Write to the four repos, but every change needs a pull request with passing checks, and release tags are blocked by ruleset | Remove the collaborator, change its password |
| Claude's staging key | Run `pmp-staging` commands on home-vps1 from the Mac's address only | `install.sh --claude-access-off` |
| OVH, Cloudflare, Google, GitHub, Apple, Atlassian logins | See "An account is locked out or taken over" | Reset the password, sign out all sessions, check 2FA devices |

**Privacy note.** If personal information (customer names, emails, order details) may have been seen
by someone it shouldn't, decide whether it is an eligible data breach under Australia's Notifiable
Data Breaches scheme and, if so, tell the people affected and the regulator. Whether the business
falls under that scheme at its size is not settled here. [To confirm: with the accountant or a
lawyer, before launch.] Whatever the answer, telling affected customers promptly is the decent thing.

### An account is locked out or taken over

**Detect:** a login or 2FA that stops working; a "new sign-in" or password-reset email you didn't
ask for; sessions or devices you don't recognise.

**Target:** the same day for services you can reset by email; OVH, Apple and Google recovery can take
days (their timing, not yours).

**Do:** work out which link of the chain failed. Everything depends on a short chain: **Apple Passwords** (logins) → **iCloud Notes** (2FA recovery
codes, one note per service) → **Google Authenticator** on your phone (synced to a Google account)
→ the **business Gmail** (the reset address for most services, with its own 2FA, a recovery address
and phone, and a passkey in Apple Passwords). Lose the phone or the Apple account and the whole
chain is at risk, because they are one person's.

| Locked out of | Try, in order |
| --- | --- |
| Apple Passwords / iCloud | Apple's account recovery with your recovery contact or key if you set one up. [To confirm: whether one is set up; see "Known gaps"] |
| Business Gmail | Google's recovery with the recovery address and phone; the passkey device |
| OVH (domain, VPS) | The 2FA recovery codes (iCloud Notes), then OVH's account recovery by email and ID |
| Cloudflare (DNS, email routing) | The 2FA recovery codes, then Cloudflare's account recovery. DNS keeps working while you're locked out; you just can't change it |
| GitHub (yours) | Recovery codes, a saved passkey or Mobile app; the machine account can still open pull requests |
| Stripe, HubSpot, Resend, Atlassian, Tailscale | Reset by email to the business Gmail; recovery codes where they exist |

If an account is **taken over** rather than locked out: change its password and 2FA from another
device, sign out all sessions, then read its audit or login history. A taken-over Cloudflare means
DNS and email routing are the attacker's: check the records (sheet 3) and rotate every secret that
arrives by email. Taken-over OVH means the server and domain: contact OVH support immediately.

### The domain expires or is hijacked

**Detect:** OVH's renewal notices; the site and email fail together; `dig NS picklemypaddle.com`
shows unfamiliar nameservers; `whois` shows changes you didn't make.

**Do:** *Expiry:* renew at once ([sheet 5](run-sheets.md#5-renew-the-domain-and-the-vps)); the
website and email stop meanwhile, because every record is under the domain. *Hijack:* contact OVH
support about the transfer, ask for the registrar lock, then restore the nameservers (sheet 3) and
treat your email as read by someone else: rotate secrets that were reset by email.

**Prevent:** the renewal needs a **payment method on file** (none is stored today); calendar 14 Sep
and 1 Oct 2027. [To confirm: that the registrar transfer lock is on at OVH.]

**Target:** renewal the same day; a hijack depends on OVH.

### A release is bad

**Detect:** `update.sh deploy` rolled back by itself and printed why; or the site is wrong after
it said it was live; or customers or you see errors.

**Do:** [sheet 2](run-sheets.md#2-deploy-or-update-the-production-stack-and-roll-back-a-bad-release),
"Roll back a bad release". If a database change came with it and the old code can't read it, also
restore the data from the backup taken just before the deploy (sheet 6). **Always take a manual
backup (sheet 6, part A) before a release that changes the database.**

**Target:** 15 minutes.

### Order data is lost or corrupted

**Detect:** the admin shows missing or strange orders; `…/api/status` says the database is
unreachable or the migration number is wrong; the service won't start; a disk filled up.

**Do first:** stop the service (`sudo docker compose -p pmp-production stop integrations`), then take
a manual backup of whatever is there ([sheet 6](run-sheets.md#6-back-up-and-restore-the-order-data)
part A) even if it looks damaged, so nothing gets worse.

**Recover:** check the newest backup restores into a scratch database (part B) and that its order
count is what you expect, then replace the live data (part C), then fill the gap from Stripe,
HubSpot and the alert emails (part C, step 5). If the disk is full, free space first
(`sudo docker image prune`; logs are already capped) and look for what filled it.

**Target:** 1 day; up to 24 hours of the newest orders may need rebuilding by hand.

### The Mac, or the SSH key, is lost or stolen

The Mac Studio holds: the VPS SSH key (passphrase-protected), Claude Code's staging key, the
`gh` login, the staging VM itself, the repo clones and the Tailscale device.

**Detect:** the Mac is missing, stolen, broken beyond repair, or was unlocked and signed in while
someone else had it.

**Do first, from another device:** (1) Tailscale admin console → remove the Mac and any device you
can't account for; (2) GitHub → sign out all sessions, remove the machine account as collaborator
if its login was on the Mac; (3) change the Apple, Google and OVH passwords if the Mac was
unlocked and signed in.

**Get back into the VPS:** the SSH key is only on the Mac. Use OVH's customer panel to reach the
server (rescue mode or console [To confirm: how, and that it works for your account]), add a new
public key to `~ubuntu/.ssh/authorized_keys`, and remove the old one. Make a new key on the new
Mac (sheet 4, "SSH key to the VPS").

**Rebuild staging:** it is only test data. Follow [the staging runbook for home-vps1](staging-home-vps1.md)
once you have a machine to run it on. Production is unaffected.

**Target:** the VPS reachable again within a day; staging when convenient.

### Staging (home-vps1) is lost

Nothing customers see depends on it, and it holds test data only. You lose the ability to test a
release before shipping it, so **don't release** until staging is rebuilt
([runbook](staging-home-vps1.md)).

### A service we depend on is down

| Service | Effect | What to do |
| --- | --- | --- |
| Stripe | Customers can't pay; paid orders may show later | Nothing: the checkout return and the events poller recognise payments when it is back. Check **Check payment** items afterwards |
| Resend | Emails queue and are retried for about 22 hours, then marked failed | Tell a customer yourself if it is urgent; use **Retry** on failed ones |
| HubSpot | The CRM mirror lags; orders are unaffected (the admin is the master) | `crm-resync` once it is back |
| Cloudflare (DNS) | The site and email are unreachable by name | Wait; if it is long, sheet 3 describes moving DNS elsewhere |
| GitHub / GHCR | You can't release or deploy; the running site is unaffected | Wait |
| Tailscale | The order admin is unreachable; the public site is unaffected; SSH to the VPS is separate | Wait; SSH in and check the server if urgent |
| OVH | The VPS is down | OVH's status page and a ticket; then "The VPS is lost" if it is long |

### You are unavailable

Today **no one else can open the logins, the recovery codes or the SSH key**: everything sits in one
person's Apple account and phone. The site keeps running without you (no timer deploys anything, and
renewals fail only if the payment method is missing), but nothing can be fixed or renewed. This is
the largest risk on this page: see "Known gaps".

## Backup plan

| What | How often | Where | Kept | Restored by |
| --- | --- | --- | --- | --- |
| The order database (`pg_dump`) | Nightly, 02:30 Sydney time | `/var/backups/picklemypaddle/production` on the VPS (root only); staging has its own | 30 days | [Sheet 6](run-sheets.md#6-back-up-and-restore-the-order-data), parts B and C |
| Paddle photos (archive) | Nightly, with the database | the same folder | 30 days | Sheet 6, part C |
| The whole VPS (disk snapshot) | Daily, about 08:49 UTC, by OVH | OVH (on-shore) | [To confirm: how many OVH keeps] | Sheet 6, part D |
| Code, CI, runbooks | Every merge | GitHub, four public repos; clones on the Mac | Indefinitely | `git clone` |
| Secrets | **Not backed up by design** | Only on the VPS (root, 600) | n/a | Re-issue each from the service's own dashboard (sheet 4). Nothing in them can't be reissued |
| Staging data | Nightly, on home-vps1 | Test data only | 30 days | Not needed |

**Why 30 days.** The privacy policy says deleted customer data "can remain in our backups for up to
30 days". Any copy made anywhere else (a laptop, a cloud folder) must be deleted inside that window
too, and if it is ever encrypted the policy can say so (SCRUM-44 comment on retention).

**Production has no backups today** because orders are off and the database doesn't run
([production runbook, step 6 of "Switching orders on"](production-ovh-vps.md#switching-orders-on)
creates the timer). **Check the first backup exists the morning after you switch orders on.**

**What isn't covered, stated plainly.** (1) There is **no copy outside OVH**: if the server and
OVH's snapshots are both lost or corrupted, the order data is gone. (2) **No human has restored a
backup**; CI restores into a scratch database on every infra change, which proves the commands and
the file format, not the server. (3) **A failed backup is silent**: nothing alerts you; the weekly
look in the [deployment guide](deployment-guide.md#a-weekly-look-five-minutes-once-orders-are-on)
is the only check. (4) Backups sit on the same disk as the data they protect, so they don't survive
the disk or a compromise. These were considered on 20 Dec 2026 and **accepted until the first
drill** (SCRUM-135).

## What lives where, and the recovery material

[as-built.md](../docs/as-built.md) is the full inventory. The recovery material is:

| Material | Where | Who can open it |
| --- | --- | --- |
| Account logins | Apple Passwords (iCloud Keychain) | Attila |
| 2FA recovery codes | iCloud Notes, one note per service | Attila |
| 2FA codes | Google Authenticator on the phone, synced to a Google account | Attila |
| VPS SSH key | The Mac only; passphrase in Apple Passwords | Attila |
| Business mailbox | A Google account with 2FA, recovery address and phone, a passkey in Apple Passwords | Attila |
| Production secrets | `/etc/picklemypaddle/*.env` on the VPS (root, 600) | Root on the VPS |

**The rule:** none of this, or anything like it, goes in a repo, a ticket or a chat. Only *where*.

## Known gaps (decisions for you)

Each is a choice, not a defect. None is done today. **Decided 21 Dec 2026: they remain gaps for now.**
Look at them again **three months after orders go live in production** (calendar it on the go-live
day), with what the first months showed: whether a backup failed, how often a login was lost, how
the weekly look went.

1. **One person, one Apple account.** Options: Apple's Legacy Contact and Recovery Contact, or a
   sealed recovery sheet held by someone you trust.
2. **The SSH key exists on one machine.** Options: an encrypted copy kept somewhere separate, and
   confirm OVH's rescue or console path works for you.
3. **No off-site backup copy** and **no restore drill** (SCRUM-135).
4. **No alert when a backup fails.**
5. **OVH has no payment method on file** (renewals due 14 Oct 2027).
6. **Whether `ubuntu` has passwordless sudo** [To confirm: SCRUM-55] and whether to change it before
   live keys go on the VPS.
7. **Whether the business falls under the Notifiable Data Breaches scheme** is unconfirmed.

## Keeping this true

- Any infra change updates the matching run-sheet in the same pull request (the repo rule).
- Review this plan: after the first production release, when orders are switched on, after each
  drill, and at least twice a year (June and December).
- When a drill is run, write the date and the result under that sheet's "Last tested" line, and fix
  every gap the drill found before closing it.
