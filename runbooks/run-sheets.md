# Run-sheets: the jobs you do by hand

Jira: SCRUM-44. Six checklists for the jobs that matter on a bad day. They are written to be
followed by one person, alone, without remembering anything. For *what* has gone wrong and *which*
sheet to start with, use the [disaster recovery plan](disaster-recovery.md). For how the pieces fit
together, read the [deployment guide](deployment-guide.md) first.

**How to read a step.** Each step says where to do it (**Mac**, **VPS**, or a website), what to do
and what you should see (**Expect**). If what you see differs, stop and use "If it doesn't work" at
the end of the sheet. Commands are copied from the runbooks they came from; nothing here is new
behaviour. `<the VPS address>` is whatever OVH's panel shows for the server: it is never written in
this repo.

**None of these has been run as a drill.** Every sheet ends with "Last tested: never" until someone
runs it and records the date and result (SCRUM-135 is the story for that). The commands come from
runbooks that were used when the system was built, and the scripts behind them are tested in CI,
but a sheet that has never been followed end to end can still have a gap. When you find one, fix
the sheet in the same pull request as anything else you change.

**No secrets are written here.** Where a step needs a password, key or recovery code, it says where
it lives (see [as-built.md](../docs/as-built.md#secrets-where-each-one-lives)). Never paste one into
a chat, a ticket or this repo.

Contents: [1. Build a new VPS](#1-build-a-new-vps-from-scratch) ·
[2. Deploy, update and roll back](#2-deploy-or-update-the-production-stack-and-roll-back-a-bad-release) ·
[3. Move DNS](#3-move-dns) · [4. Rotate a secret or change a setting](#4-rotate-a-secret-or-change-a-setting) ·
[5. Renew domains and the VPS](#5-renew-the-domain-and-the-vps) ·
[6. Back up and restore](#6-back-up-and-restore-the-order-data)

---

## 1. Build a new VPS from scratch

**When:** the VPS is lost, compromised or being replaced. **Where:** your Mac, OVH's website,
Cloudflare's website, then the new VPS. **Takes:** a few hours, mostly waiting for DNS and
certificates. **Needs:** your OVH and Cloudflare logins (Apple Passwords), your SSH key (Mac), and
the secrets list in [as-built](../docs/as-built.md#secrets-where-each-one-lives).

If you are replacing a server that still runs, take a manual backup first (sheet 6, part A).

1. **Order the server.** OVH → **VPS** → VPS-1, location **Australia (Sydney)**, image **Ubuntu 26.04**,
   12-month term. Choose "SSH key" at install only if you have the public key to hand; otherwise
   use the password OVH emails you for the first login only.
   *Expect:* OVH shows the server as running with an address. Note the address on paper.
   *Why Sydney:* the privacy policy says data is stored in Australia, and the location can't be
   changed once bought.
2. **Log in as `ubuntu` from your Mac.** `ssh ubuntu@<the VPS address>`. If you have no SSH key
   pair, make one on the Mac (`ssh-keygen -t ed25519`), give it a passphrase, and save the
   passphrase in Apple Passwords.
   *Expect:* a shell prompt on the new server.
3. **Put your key on it, then turn off passwords.** On the Mac: `ssh-copy-id ubuntu@<the VPS address>`.
   Then on the VPS write the hardening file:
   ```bash
   sudo tee /etc/ssh/sshd_config.d/00-hardening.conf >/dev/null <<'CONF'
   PasswordAuthentication no
   PermitRootLogin no
   CONF
   sudo sshd -t && sudo systemctl reload ssh
   ```
   *Expect:* `sshd -t` prints nothing. **Before you close this session**, open a second terminal and
   check `ssh ubuntu@<the VPS address>` still works with your key.
4. **Firewall.** On the VPS:
   ```bash
   sudo ufw limit 22/tcp && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw allow 443/udp
   sudo ufw enable && sudo ufw status
   ```
   *Expect:* the four rules, status active. Docker can bypass ufw for any port a container
   publishes; the production compose file publishes only 80 and 443.
5. **Updates and Docker.** On the VPS: `sudo apt update && sudo apt -y upgrade`, then
   `sudo apt -y install unattended-upgrades docker.io docker-compose-v2 git`. Don't add `ubuntu` to
   the `docker` group (it is root-equivalent; use `sudo docker …`).
   [To confirm at the first drill: these are the package names the current VPS was built with.]
   *Expect:* `sudo docker version` shows a Server section, and `sudo docker compose version` works.
6. **Get the repo and run the pre-flight check.**
   ```bash
   git clone https://github.com/thehunfromoz/picklemypaddle-infra.git ~/picklemypaddle-infra
   cd ~/picklemypaddle-infra && sudo ./production/install.sh --check
   ```
   *Expect:* checks pass **except** "DNS points here", which passes after step 7.
7. **Point DNS at the new server.** Sheet 3, "Only change the server address". Wait until
   `dig +short www.picklemypaddle.com` (on the Mac) shows the new address.
8. **Install the gateway.** `sudo ./production/install.sh`.
   *Expect:* it ends with "Done" and "no site release is deployed yet", and both
   `https://www.picklemypaddle.com` and `https://picklemypaddle.com` answer with a valid certificate.
   If it waits and then fails on the certificate, see "If it doesn't work".
9. **Join the tailnet** (the admin needs it). Install Tailscale from its official apt repository for
   Ubuntu 26.04 (the steps and the key are in the
   [production runbook](production-ovh-vps.md#tailscale-and-the-order-admin-scrum-71)), then
   `sudo tailscale up --hostname=pmp-prod --advertise-tags=tag:pmp-prod` (no `--ssh`).
   *Expect:* the Tailscale admin console shows `pmp-prod`, tagged. If the old server is still
   listed under that name, remove it first, or the new one becomes `pmp-prod-1`.
   Then serve the admin: the "Serve the admin (once)" block in the same runbook.
10. **Deploy the site.** Sheet 2, "Deploy a release".
11. **Bring the orders back (only if orders were on).** Create `/etc/picklemypaddle/postgres.env` and
    `/etc/picklemypaddle/integrations.env` (root, 600) as in
    [Switching orders on](production-ovh-vps.md#switching-orders-on), steps 1 to 3. The settings
    come from where each secret lives (Resend, Stripe, HubSpot dashboards; Apple Passwords). **A
    new database password is fine here**, because the new server has no data volume yet. Do steps 1
    to 3 there but set `PMP_ORDERS=closed` for now. Then, in this order: (a) start **only** the
    database, `sudo docker compose --project-directory . -f compose.production.yml up -d --wait postgres`
    (in `/opt/picklemypaddle/production`); (b) restore the data with sheet 6, part C, **steps 2 and 3
    only** (the service doesn't exist yet, so skip its stop and start); (c) do step 4 of "Switching
    orders on" (the service starts and brings the database up to date) and check `/api/status`;
    (d) set `PMP_ORDERS=open` and do step 5, which opens the door. **Where the dump comes from:** see
    "Where the data comes from" at the top of sheet 6, part C.
12. **Stripe's webhook.** If the address in the webhook is the domain (it is), nothing changes. Check
    in Stripe → Developers → Webhooks that the endpoint shows recent successful deliveries after
    the server is back.
13. **Backups.** Create the nightly backup timer (step 6 of "Switching orders on"), run one backup by
    hand, and check the file exists.
14. **Last of all:** raise HSTS only after a week of clean HTTPS
    ([runbook](production-ovh-vps.md#raise-hsts-after-a-week)); the default is one day on purpose.

**If it doesn't work.** Certificate fails: the `A` record is wrong, Cloudflare has it proxied
(must be **DNS only**), or ports 80/443 are blocked; the reason is in
`sudo docker compose -p pmp-production logs --tail 50 gateway`. Let's Encrypt allows only a few
failures per hour: wait before retrying. Locked out of SSH: OVH's panel has a rescue mode and a
console for the VPS. [To confirm at the first drill: where in OVH's panel, and that the console path
works with your account.]

**Last tested: never.**

---

## 2. Deploy or update the production stack and roll back a bad release

**When:** a release is ready (the commit staging ran, signed off), or a live release is bad.
**Where:** GitHub, then the VPS. **Needs:** only you (releases and tags are yours). Detail:
[production runbook, "Deploying a release"](production-ovh-vps.md#deploying-a-release).

**Deploy a release**

1. **Check staging runs the commit you mean to release.** `ssh pmp-staging status` shows the live
   commit; the site repo's commit page shows a green `staging/home-vps1` tick. Your UAT is done.
2. **Publish the release.** GitHub → `picklemypaddle-site` → **Releases** → **Draft a new release** →
   **Choose a tag** → type `vX.Y.Z` → **Create new tag on publish** → Target `main` (or the exact
   commit staging runs) → **Publish release**. Wait for the `Release` workflow to go green
   (Actions tab).
   *Expect:* the workflow succeeds. It fails for a commit that never went through `main`.
3. **Deploy.** On the VPS: `sudo /opt/picklemypaddle/production/update.sh deploy vX.Y.Z`.
   Open the compare link it prints, read what changes, answer `y`.
   *Expect:* it ends with "is live at https://www.picklemypaddle.com", and
   `https://www.picklemypaddle.com/version.txt` shows the release's commit.
4. **If it refuses or fails,** it has already put the previous release back and printed why (also in
   `sudo cat /var/lib/pmp-production/site.failed`). The table "If something's wrong" in the
   production runbook lists each message.

**Deploy a new integrations release (orders on)**

`update.sh` deploys site releases only. For integrations: publish the release on the integrations
repo the same way, then:

1. `sudo nano /opt/picklemypaddle/production/.env` and set `INTEGRATIONS_VERSION=vX.Y.Z`.
2. `cd /opt/picklemypaddle/production && sudo docker compose --project-directory . -f compose.production.yml up -d --wait postgres integrations`
3. Check from inside:
   `sudo docker compose -p pmp-production exec -T integrations wget -qO- http://127.0.0.1:8080/api/status`.
   *Expect:* `"env":"production"` and `"database":{"reachable":true,…}` with the migration number
   equal to the latest.
4. If it doesn't turn healthy, put the previous `INTEGRATIONS_VERSION` back and run step 2 again.

**Roll back a bad release**

1. **Site:** `sudo /opt/picklemypaddle/production/update.sh rollback`. `update.sh status` names the
   rollback target first.
   *Expect:* it redeploys the release that ran before the last successful one, through the same
   checks, and ends with "is live".
2. **Integrations:** set the previous `INTEGRATIONS_VERSION` and run step 2 above. A migration that
   already ran is **not** undone. If a release changed the database and the old code can't read
   it, restore the data (sheet 6) as well; you lose whatever was entered since.
3. If the gateway itself is broken after an `install.sh`, `git -C ~/picklemypaddle-infra log` shows
   what changed; check out the previous commit, run `sudo ./production/install.sh`, then fix forward by pull
   request.

**Apply a change to the stack files** (compose, gateway, updater): `cd ~/picklemypaddle-infra && git pull`,
read `git log -p ORIG_HEAD..HEAD -- production/`, `sudo ./production/install.sh`. Nothing applies
itself.

**Last tested: never** (the scripts behind it are tested in CI: `tests/production-update.test.sh`).

---

## 3. Move DNS

**When:** the VPS address changes, the registrar or DNS host changes, or a record breaks. **Where:**
Cloudflare's website (records), OVH's website (the registrar: nameservers). **Needs:** your
Cloudflare and OVH logins. Records live in Cloudflare; OVH is the registrar only.

**Only change the server address** (a new VPS)

1. Cloudflare → `picklemypaddle.com` → **DNS** → **Records**. Edit the `A` record for `@` and the
   `A` record for `www` to the new address. Keep both **DNS only** (grey cloud), never proxied:
   Caddy gets its own certificates and needs the real server to answer.
   *Expect:* both rows show the new address and "DNS only".
2. On the Mac: `dig +short www.picklemypaddle.com` and `dig +short picklemypaddle.com`.
   *Expect:* the new address. Until it shows, the old one is still cached.
3. There is no `AAAA` record. If the new VPS has IPv6 and you add one, do it only after IPv6
   connectivity is confirmed.

**The records that must exist** (names only; check each after any DNS change)

| Record | Name | Purpose |
| --- | --- | --- |
| `A` | `@`, `www` | the website (DNS only) |
| `MX` and `TXT` (SPF) | `@` | Cloudflare Email Routing (receiving at sales@, info@, attila@) |
| `CNAME` | `send`, `rsend` | Resend's sending and bounce domains |
| `TXT` | `resend._domainkey` | Resend's DKIM |
| `TXT` | `_dmarc` | `v=DMARC1; p=none;` (monitor only for now) |

Cloudflare's Email Routing page and Resend's domain page show the exact values to use; copy them
from there, not from memory. *Expect after a change:* Resend's domain shows **Verified**, and a
test email to `sales@` arrives in the business mailbox.

**Move the nameservers** (changing DNS host: only if Cloudflare has to be replaced)

1. Recreate every record in the table above at the new DNS host **before** switching.
2. Check **DNSSEC** at OVH: if it is on, remove the `DS` record at the registrar first, or the
   domain stops resolving. (It was off at the last move, 15 Oct 2026.)
3. OVH → **Domains** → `picklemypaddle.com` → **DNS servers** → replace with the new host's.
   [To confirm at the next move: menu names in OVH's panel.]
4. Wait; check `dig NS picklemypaddle.com` and each record. Don't delete the old zone for a week.

**If it doesn't work.** Website gives a certificate error: the `A` record points elsewhere, or
Cloudflare has it proxied. Email stops: compare the records in the table with Cloudflare's Email
Routing and Resend's domain pages. A domain that stops resolving entirely: the registrar's
nameservers or a stale `DS` record.

**Last tested: never.**

---

## 4. Rotate a secret or change a setting

**When:** a key is leaked or expiring, a person leaves, or a setting must change. **Where:** the
service's website, then the VPS. **The rule:** make the new one first, switch to it, check, then
delete the old one. Never paste a secret into a chat or ticket; edit files with `sudo nano`.

**Applying a change on the VPS** (every integrations setting is a line in
`/etc/picklemypaddle/integrations.env`, root, 600):

1. `sudo nano /etc/picklemypaddle/integrations.env` and change the line. Save.
2. `cd /opt/picklemypaddle/production && sudo docker compose --project-directory . -f compose.production.yml up -d --force-recreate --wait integrations`
3. Check: `sudo docker compose -p pmp-production exec -T integrations wget -qO- http://127.0.0.1:8080/api/status`.
   *Expect:* `"env":"production"`, the database reachable, and the adapters you changed
   `"configured"`. The service refuses to start with a bad combination (a test key, a live key
   without its webhook secret, a live key without `BUSINESS_ABN`) and says which.
4. To see which settings are set without showing a value: `sudo sed 's/=.*$/=…/' /etc/picklemypaddle/integrations.env`.

**Per secret**

| Secret | Make the new one | Apply | Then |
| --- | --- | --- | --- |
| Resend API key | Resend → **API Keys** → create, "Sending access" on `picklemypaddle.com` only | `RESEND_API_KEY` as above | Wait for the next real email (or use **Retry** on a failed one in the admin); Resend's logs show it sent with the new key. Then delete the old key in Resend |
| Stripe restricted key | Stripe (live mode) → **Developers → API keys** → a restricted key with the same permissions (Checkout Sessions Write; PaymentIntents, Charges, Balance, Events Read) | `STRIPE_SECRET_KEY` | Admin → **Ledger** → **Check against Stripe** (a read call that uses the new key; it should not say Stripe couldn't be checked), then delete the old key |
| Stripe webhook secret | Stripe → **Developers → Webhooks** → the endpoint → roll the signing secret | `STRIPE_WEBHOOK_SECRET` | Check recent deliveries are 200 |
| HubSpot service key | HubSpot → **Settings → Integrations → Service Keys** → rotate | `HUBSPOT_ACCESS_TOKEN` | Admin → an order's HubSpot state, or `docker compose … exec -T integrations node dist/cli/crm-resync.js` |
| Who may open the admin | n/a | `ADMIN_LOGINS` (comma-separated Tailscale logins), **and** the Tailscale admin console: invite or remove the person | Both must agree. The page "Signing in" in the admin handbook explains the symptoms |
| Order database password | **Don't rotate casually.** The data volume only opens with the password it was made with | If it is leaked: `sudo docker compose -p pmp-production exec -T postgres psql -U pmp -d pmp -c "ALTER USER pmp PASSWORD '<new>'"` **and** update `postgres.env` **and** the `DATABASE_URL` line in `integrations.env`, then restart both | [To confirm at the first drill: this procedure has not been run] |
| SSH key to the VPS | `ssh-keygen -t ed25519` on the Mac, passphrase in Apple Passwords | `ssh-copy-id`, then **test a second login with the new key** | Remove the old line from `~/.ssh/authorized_keys` on the VPS |
| GitHub commit-status token (staging; expires 1 Oct 2027) | GitHub → Settings → Developer settings → fine-grained token, commit statuses on the site and integrations repos only | On home-vps1: `sudo ./staging/install.sh --set-token` | Merge anything; the next deploy posts a status |
| Staging Stripe key | as above, test mode | home-vps1: `sudo ./staging/install.sh --set-stripe-key` | `ssh pmp-staging settings` |
| Blog editor GitHub App secret (staging) | The GitHub App's page → generate a new client secret | home-vps1: `sudo ./staging/install.sh --set-editor-app` | Open the editor |
| Claude Code's staging access | `ssh-keygen` on the Mac (no passphrase), as in the Mac runbook | home-vps1: `sudo ./staging/install.sh --claude-access <key-file> <the Mac's tailnet address>` | `ssh pmp-staging status`. To cut it off at once: `--claude-access-off` |
| Account passwords and 2FA (OVH, Cloudflare, Google, GitHub, Atlassian, HubSpot, Stripe, Resend) | In each service | Save the new login in Apple Passwords and the new recovery codes in iCloud Notes | Sign out and in again |

If a secret **may have been seen by someone else**, rotate it first and investigate second; the
[disaster recovery plan](disaster-recovery.md#a-secret-has-leaked) lists what each leak exposes.

**Last tested: never.**

---

## 5. Renew the domain and the VPS

**When:** before **14 Oct 2027** (both were bought on 14 Oct 2026 for one year). **Where:** OVH's
website. **The catch:** the account has **no payment method stored**, so auto-renew is on but
cannot charge. Add one, or pay by hand.

1. **14 Sep 2027** (calendar it): OVH → account → **Payment methods** → add one (or plan to pay the
   renewal invoice by hand).
2. **1 Oct 2027** (calendar it): check OVH's renewal notices reached your main email; check that the
   GitHub status token was replaced (sheet 4; it expires that day).
3. Renew: OVH → **Domains** → `picklemypaddle.com` → renew, and **VPS** → VPS-1 → renew. [To confirm
   at the next renewal: menu names in OVH's panel.]
   *Expect:* the new expiry date shows on both, a year on.
4. If the domain **expires**: renew immediately (registrars keep a grace period; the length is
   [To confirm: OVH's grace period for .com]). Until then the website and order emails (the DNS
   records) may stop.

Other dates that need doing, from [as-built](../docs/as-built.md#dates-to-calendar):
the site `.trivyignore` (31 Mar 2027), each July (Australia Post's postage table), each December
(next year's NSW public holidays), monthly (`install.sh` to refresh Caddy). They are Jira reminders
(SCRUM-45); this sheet doesn't repeat them.

**Last tested: never** (no renewal has happened yet).

---

## 6. Back up and restore the order data

**What exists today.** Each stack (staging, production) backs up nightly at 02:30 Sydney time: a
`pg_dump` and an archive of the photos, into `/var/backups/picklemypaddle/<stack>` on the same
server (root, 700), kept 30 days. **Production has these only once orders are switched on** (step 6
of "Switching orders on" creates its timer). OVH also takes its own daily snapshot of the whole VPS
(about 08:49 UTC). **There is no copy outside OVH, and no human has restored either kind yet.** CI
restores a backup into a scratch database on every infra change (`tests/backup.test.sh`).
What this means is in the [disaster recovery plan](disaster-recovery.md#backup-plan).

**A. Take a manual backup** (before any risky change)

1. On the VPS: `sudo /opt/picklemypaddle/production/backup.sh`.
   *Expect:* two new files, `db-<time>.dump` and `photos-<time>.tar.gz`, in
   `sudo ls -lh /var/backups/picklemypaddle/production`, and a log line with sizes only.
2. To keep one **off the server**, copy both files to your Mac with `scp` (as `ubuntu`, after
   `sudo cp` into your home folder and `sudo chown ubuntu` on the copies; the folder is root-only)
   and delete the copies on the server afterwards. The files hold customer details: keep them on
   the Mac's encrypted disk, and delete them within **30 days** (the privacy policy's limit).

**B. Check a backup restores (the drill)** — into a scratch database, touching nothing live

```bash
cd /opt/picklemypaddle/production
f=$(sudo sh -c 'ls -t /var/backups/picklemypaddle/production/db-*.dump | head -n1'); echo "$f"
sudo docker compose -p pmp-production exec -T postgres psql -U pmp -d pmp -c 'CREATE DATABASE restore_check'
sudo cat "$f" | sudo docker compose -p pmp-production exec -T postgres pg_restore -U pmp -d restore_check --no-owner
for db in pmp restore_check; do
  echo -n "$db: "; sudo docker compose -p pmp-production exec -T postgres psql -U pmp -d $db -tAc 'select count(*) from orders'
done
sudo docker compose -p pmp-production exec -T postgres psql -U pmp -d pmp -c 'DROP DATABASE restore_check'
```

*Expect:* the two counts match (if the backup is from tonight and nothing has been ordered since).
Write the date and the counts under "Last tested" below.

**C. Replace the live data with a backup** (everything since that backup is lost)

*Where the data comes from.* After a **lost server** the nightly dumps are lost with it. What is left
is (1) any copy you made with part A, step 2 (the only one outside OVH, and only as new as you made
it), and (2) OVH's snapshot, if OVH still holds one for a server that is gone. [To confirm at the
first drill: whether OVH's snapshots survive the loss or termination of the VPS.] To get a dump out
of a snapshot: restore the snapshot onto a spare or the rebuilt VPS (part D) or boot rescue mode,
copy the newest `db-*.dump` and `photos-*.tar.gz` from `/var/backups/picklemypaddle/production`
to your Mac, then continue on the clean server. If there is neither, the order data is gone and
part C, step 5 is all that is left. The "orders back in a day" target depends on one of these existing.

1. Stop the service so nothing writes: `sudo docker compose -p pmp-production stop integrations`.
2. Database:
   `sudo cat "$f" | sudo docker compose -p pmp-production exec -T postgres pg_restore -U pmp -d pmp --clean --if-exists --no-owner`
   (`$f` as in part B, or the dump you copied back from the Mac).
3. Photos:
   ```bash
   p=$(sudo sh -c 'ls -t /var/backups/picklemypaddle/production/photos-*.tar.gz | head -n1')
   sudo cat "$p" | sudo docker run --rm -i -v pmp-production-photos:/dst postgres:18-alpine sh -c 'rm -rf /dst/* && tar -C /dst -xzf - && chown -R 1000:1000 /dst'
   ```
4. Start it again: `sudo docker compose -p pmp-production start integrations`, then check
   `…/api/status` as in sheet 2.
   *Expect:* the database reachable and the migration number what it was.
5. **Fill the gap.** Orders placed after the backup are not in it. They can be rebuilt in part: paid
   ones from Stripe's payments (the events poller picks up what it can), the rest from HubSpot's
   deals and the new-order alerts in the business mailbox. Tell affected customers by email.

**D. Restore the whole VPS from OVH's snapshot**

1. OVH → **VPS** → VPS-1 → **Backups** → choose the snapshot → restore. This **replaces the server's
   disk** with that snapshot: everything since is lost, and the site is down while it runs.
   [To confirm at the first drill: the menu path, how long it takes, whether it keeps the server's
   address, how many snapshots OVH keeps.]
2. After it boots: check `https://www.picklemypaddle.com`, `sudo docker compose -p pmp-production ps`,
   `update.sh status`, `sudo tailscale status`. If the address changed, do sheet 3.

When the server is *rebuilt* (not just restored), part D's whole-disk restore also brings back the
old files and anything an attacker left: after a compromise use it only to fetch the dump and photos.

**Last tested: never.** (Part B has run on **staging only** in CI against a scratch database; no
human has run A, B, C or D on a real server.)
