# Interactive setup and automation

Use the [quick start](README.md#quick-start) on **fresh Ubuntu Server 24.04 LTS**, amd64 or arm64, booted with systemd. On a Raspberry Pi, first [flash the image and connect as deploy](pi.md#1-prepare-the-pi). On a VPS, [start with a key-based root login](init.md#1-prepare-access-on-your-computer). Keep the original connection open. The installer is for provisioning a new host. For an existing production machine, start with the [security review](security.md).

## Review before running

The [phone command](README.md#quick-start) runs a short shell script served from GitHub Pages. This launcher can change when the repository is updated. It downloads a fixed revision of the installer and verifies the file before invoking Python. Use a normal interactive SSH shell with a terminal, curl, Python 3 and sudo (unless root). Don't prefix the pipe with sudo.

To inspect the exact release without piping a launcher to a shell, download and check it first. Run these blocks in the same terminal.

```bash
file=$(mktemp) &&
curl -fsSL https://raw.githubusercontent.com/mattbrc/server-init/b21fc30b0d8504e9bd497764ceebefa7a5bdfed5/setup.py -o "$file" &&
printf '%s  %s\n' 'cbbc62737c1acaf579fa7d84ff01851c66390372526fdb5037d8700d35dd7014' "$file" | sha256sum -c - &&
less "$file"
```

Continue only if verification succeeds and you trust the file. Exit the viewer with `q`.

```bash
sudo --preserve-env=SSH_CONNECTION /usr/bin/python3 -I "$file"
rm -f "$file"
```

## Coding first

1. Pick your machine and **1**, then choose `codex`, `claude` or `both`. The SSH and UFW option is separate. Review the printed selection before answering `y`.
2. The installer creates an unprivileged `dev` account if needed. Paste only your **public** development key when prompted. If you skip it, enter the account from your admin shell with `sudo -iu dev`. Existing authorized keys are preserved.
3. Sign in as `dev`, run `tmux new -As work`, then use `codex login --device-auth` or `claude auth login`. Complete sign-in in your own browser. See [browser and SSH troubleshooting](cli.md).
4. Start `codex` or `claude` in a trusted project directory. Detach with Ctrl-b then d. Run the same tmux command to return.

## Hand off to an agent

The installer leaves `/usr/local/bin/server-init` available to all users. Its `--help` includes the agent workflow even without a checkout. See the [VPS example](README.md#hand-off-to-an-agent) or give the agent a task like this for a Pi.

> I'm on an Ubuntu Raspberry Pi. I want a Discord bot with PM2 and a local PostgreSQL database. Check the machine and run `server-init --help`. Preview the minimum additions with `--dry-run`. Tell me which accounts and ports are involved, flag any conflicts and give me the exact admin command. Don't apply changes or read secrets.

For this example the agent can run the following **as dev**.

```bash
server-init --target pi --install pm2,postgres --dry-run
```

A preview lists the requested changes without modifying the host. It assumes a fresh system. Checks that require root, such as existing cluster detection, run during installation. Review the plan, then run this in **your separate admin session**.

```bash
sudo server-init --target pi --install pm2,postgres --apply
```

Keep your agent outside the sudo group. It can help prepare code, tests and deployment commands. Review the release before running it as `appsvc`. Never give the agent your sudo password, private keys, one-time codes or production secrets.

## Command reference

Run `sudo --preserve-env=SSH_CONNECTION server-init` to reopen the menu. For automation, pass both `--target pi` or `--target vps` and `--install` with comma-separated names. Explicit selections default to a preview. Only `--apply` makes changes. Before the first install, use `python3 -I setup.py` in a trusted checkout in place of `server-init`. Use `sudo -n` for an already authorized, non-prompting admin session.

| Name | Result |
| --- | --- |
| `base` | Always included. Git, tmux, curl, SSH client, sudo, nano, less, CA certificates and the installer command |
| `updates` | Enable periodic Ubuntu security updates and APT timers |
| `fail2ban` | Configure and verify an SSH jail on TCP 22 |
| `codex`, `claude` | Install the [official standalone tools](cli.md) under `dev`. Existing commands get a version check |
| `node` | Install nvm and Node.js LTS under `dev` for development |
| `pm2` | Set up separate Node, PM2, log rotation and a startup unit under `appsvc`. [Start an app](services.md#2-start-one-process) and run `pm2 save` |
| `postgres` | Create [PostgreSQL 16](postgres.md), `myapp` and the `appsvc` owner. Local socket only |
| `caddy` or `nginx` | Install one proxy and leave a fresh service disabled. Nginx includes Certbot. Follow [hosting](hosting.md) to add a site |
| `cloudflared` | Add Cloudflare's APT repository and install the connector. [Configure Access, token and route](hosting.md#cloudflare-tunnel) separately |

Example for a VPS with an API and a public site. Replace `--dry-run` with `--apply` and run as admin only after review.

```bash
server-init --target vps --install updates,fail2ban,codex,node,pm2,postgres,caddy --dry-run
```

The pinned command freezes the installer source. Ubuntu packages, vendor CLI downloads and npm packages can change. Review third-party sources before installing. The script refreshes APT indexes and installs the selected packages. It does not perform a full OS upgrade or reboot.

## Protect your SSH access

SSH and UFW setup is **interactive only**. It appears when connected over SSH on TCP 22 with `SSH_CONNECTION` preserved and no previous Server Init SSH drop-in. The machine selection controls the inbound SSH source. The Pi uses the current client IP. Reserve it in DHCP. The VPS allows TCP 22 on the host, so restrict the source at the provider firewall. Never forward SSH from a home router.

- Keep a working recovery console and two separate public keys available. Use `deploy` for administration and `dev` for coding. Only these two accounts will be allowed to SSH. Skip this option if other accounts need access.
- Test both key logins from new terminals, including sudo as `deploy`. Supply `-i path/to/key` on your computer when needed. Type `TESTED` only after both work. Press Enter to defer.
- The installer checks for a fresh UFW policy, schedules a five-minute rollback with [systemd-run](https://manpages.ubuntu.com/manpages/noble/man1/systemd-run.1.html), verifies SSH settings, enables UFW and reloads SSH. **Repeat both login tests** and type `KEEP` promptly. Enter cancels and requests immediate rollback. If the session drops, wait for the timer before retrying.
- Avoid rebooting during confirmation. The timer is transient. Rollback removes the new SSH drop-in and SSH rule and disables the previously inactive firewall. Installed packages, user accounts and UFW default policies remain. If necessary, use the console and [manual recovery commands](init.md#3-require-public-keys).

Explicit `--install` runs leave SSH configuration, login keys and UFW untouched. Fail2ban can still ban repeated failed logins. Finish [SSH and UFW setup](init.md#3-require-public-keys) separately if you skipped it.

## Reruns and interrupted installs

- Choose only the additions you need. Omitting an item leaves it installed. Existing agent commands and managed database and PM2 setups are checked on reruns. The installer refuses to take over an existing unmanaged PostgreSQL cluster or PM2 process list.
- Treat an error as a partial install. Check the failing command, `systemctl --failed` and the relevant manual guide. Inspect existing configuration before retrying. Never delete databases or PM2 state to pass a check.
- If a proxy install stops midway, its `server-init.conf` startup guard may remain under `/etc/systemd/system/caddy.service.d/` or `/etc/systemd/system/nginx.service.d/`. Inspect it, finish package repair, disable the service and remove only the installer guard before `sudo systemctl daemon-reload` and the [site setup](hosting.md).
- The installer records completion under `/var/lib/server-init`. The [quick start](README.md#quick-start) replaces its own installed command with the pinned copy. For tests in a checkout, use `python3 -B -m unittest` with Python 3.11 or newer.
