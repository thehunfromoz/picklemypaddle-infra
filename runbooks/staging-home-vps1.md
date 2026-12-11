# Staging on home-vps1 (SCRUM-107, SCRUM-108)

Staging moves from home-server (a 2011 MacBook Pro) to **home-vps1**, a UTM Ubuntu 26.04 arm64 VM
on the Mac Studio, sized like the production VPS (2 vCPU, 4 GB RAM, 40 GB disk). Everything about
the stack itself (how it works, secrets, backups, Tailscale Serve, the editor, the admin, rollbacks)
is in [staging-home-server.md](staging-home-server.md) and applies unchanged: read "home-server"
there as "the staging host". This page is only what is different on the VM, in the order to do it.

The VM only runs PickleMyPaddle and the consulting showcase site. AdventureLog and wanderer are off
for now (a separate VM comes later).

## What is different

| | home-server | home-vps1 |
| --- | --- | --- |
| CPU | x86-64, older than x86-64-v2 | arm64 (Apple Silicon), so every image is pulled as its linux/arm64 variant |
| Images | amd64 only | the same tags are multi-platform (`platforms: linux/amd64,linux/arm64`, see `working-with-claude.md`) |
| Tailnet name | `home-server.tail8bc7ae.ts.net` | `home-vps1.tail8bc7ae.ts.net` |
| Starts on boot | the laptop | a LaunchAgent on the Mac Studio runs `utmctl start home-vps1` (below) |
| Hardened like | | the OVH VPS ([production-ovh-vps.md](production-ovh-vps.md)): key-only SSH, ufw, unattended upgrades |

## Before you start (done by hand)

- The VM is built and hardened, reachable by SSH, and joined to the tailnet as `home-vps1`
  (`tailscale status` shows it).
- `/etc/picklemypaddle/` holds `github-status.token`, `integrations.env`, `editor.env` and
  `postgres.env`, copied from home-server (root-owned, mode 600). They are never put in a chat or a repo.
- The multi-arch images are published and pull on the VM: site, site-editor and integrations
  (`docker pull …:staging`, then `docker run --rm <image> uname -m` prints `aarch64`).

## 1. Install the stack

On home-vps1:

```bash
git clone https://github.com/thehunfromoz/picklemypaddle-infra.git ~/picklemypaddle-infra
cd ~/picklemypaddle-infra
sudo ./staging/install.sh --check     # pre-flight: Docker, port 8088 free, images pullable
sudo ./staging/install.sh             # installs to /opt/picklemypaddle/staging and starts it
```

`install.sh` copies `staging/.env.example` to `/opt/picklemypaddle/staging/.env` the first time. Its
host names are home-server's, so **edit that copy now** (not the example), then apply it:

```bash
sudoedit /opt/picklemypaddle/staging/.env
```

Change these three lines (everything else stays):

```
STAGING_PUBLIC_URL=http://home-vps1:8088
STAGING_SITE_ORIGINS=http://home-vps1:8088
EDITOR_PUBLIC_HOST=home-vps1.tail8bc7ae.ts.net
```

```bash
sudo ./staging/install.sh             # applies it; safe to repeat
sudo ./staging/install.sh --check
```

The order database starts empty (staging holds test data only). To keep the test orders, restore
the latest nightly backup from home-server instead: see "Restore by hand" in the home-server runbook.

## 2. Tailscale Serve (the club demos, blog editor and order admin)

```bash
sudo ./staging/install.sh --tailscale
sudo ./staging/install.sh --set-admin-logins     # your Tailscale login, for the order admin
```

This serves ports 8443 (staging), 8444 (blog editor) and 8445 (order admin) on
`home-vps1.tail8bc7ae.ts.net`. The staging link on GitHub's commit status switches to the tailnet
address. `--tailscale` takes the LAN origin from the machine's own hostname (`hostname -s`), so
`STAGING_SITE_ORIGINS` becomes `http://home-vps1:8088,https://home-vps1.tail8bc7ae.ts.net:8443`.

## 3. The blog editor's GitHub App (by hand)

The editor image is built for the address it is opened at, and GitHub sends sign-in back to the App's
callback URL, so both must name home-vps1:

1. Merge the site PR that builds the editor for `home-vps1.tail8bc7ae.ts.net` (draft until now), and
   wait for its image to publish and the updater to pull it.
2. On GitHub: the blog editor's GitHub App → callback URL
   `https://home-vps1.tail8bc7ae.ts.net:8444/api/keystatic/github/oauth/callback`.
3. `sudo ./staging/install.sh --set-editor-app` only if the App's ID or secret changed.
4. Open `https://home-vps1.tail8bc7ae.ts.net:8444/keystatic` and sign in.

## 4. Claude Code's access

On the Mac the key `~/.ssh/pmp-claude` already exists. On home-vps1:

```bash
cd ~/picklemypaddle-infra && git pull
sudo ./staging/install.sh --claude-access /tmp/pmp-claude.pub <the Mac's tailnet address>
```

Then on the Mac, point the `pmp-staging` ssh alias at the new host (`HostName
home-vps1.tail8bc7ae.ts.net` in `~/.ssh/config`) and check `ssh pmp-staging status`. This runs
as root on the VM; see "Claude Code's access" in the home-server runbook for what it allows.

## 5. Start on boot (on the Mac Studio)

UTM is a normal app, so the VM starts only after you log in to the Mac Studio:

- A LaunchAgent, `~/Library/LaunchAgents/com.picklemypaddle.home-vps1.plist`, runs
  `/Applications/UTM.app/Contents/MacOS/utmctl start home-vps1` at login (`RunAtLoad`).
- System Settings: automatic login on (not possible with FileVault), "Start up automatically after
  a power failure" on, and no sleep.
- Test it by rebooting the Mac Studio: the VM, then the stack, must come back without a step.

## 6. Cut over and retire home-server

1. Everything above passes: `ssh pmp-staging status` healthy, a merge to the site or integrations
   `main` reaches home-vps1 within about 2 minutes and the smoke tests pass, the blog editor signs in
   and publishes a post, a test order completes, the nightly backup ran.
2. Stop home-server's stack (`sudo docker compose -p pmp-staging down` there, and disable its timers)
   so only one host posts results, polls Stripe and sends test emails.
3. The follow-up PR (SCRUM-110) renamed home-server to home-vps1 in the scripts, docs and the
   commit-status name (`staging/home-server` → `staging/home-vps1`). The Penryn CPU test in
   integrations was retired separately (SCRUM-110, 11 Dec 2026). The status name isn't a required check on any repo, so the
   rename blocks no merge. Commits deployed to home-server earlier keep their old `staging/home-server`
   status; new ones post `staging/home-vps1`.

## If something's wrong

- **`exec format error`** when a container starts: the image isn't published for arm64. Check
  `docker buildx imagetools inspect ghcr.io/thehunfromoz/picklemypaddle-site:staging` lists
  `linux/arm64`.
- **The editor opens but GitHub sign-in fails**: the App's callback URL still names home-server, or
  the running editor image is older than the home-vps1 build (`ssh pmp-staging status`).
- **The site works over Tailscale but `/api` is refused from the LAN address**: `STAGING_SITE_ORIGINS`
  doesn't list `http://home-vps1:8088` (see step 1).
- **The VM didn't start after a reboot**: the Mac Studio wasn't logged in (step 5), or
  `utmctl start home-vps1` names a different VM than UTM shows.
