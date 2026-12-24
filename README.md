# Server Init

Set up **Ubuntu Server 24.04 LTS** on a cloud VPS or Raspberry Pi for coding over SSH and running apps. Use the interactive installer, let a coding agent preview a plan, or follow the individual guides.

## Quick start

Connect to your fresh Ubuntu server over SSH as root or a sudo administrator. On your phone, [open the quick start](https://mattbrc.github.io/server-init/) and tap **Copy command**, or type this in the terminal.

```bash
curl -fsSL https://mattbrc.github.io/server-init/go | sh
```

This runs the [launcher](docs/go) from GitHub Pages. It checks the downloaded [installer](https://github.com/mattbrc/server-init/blob/b21fc30b0d8504e9bd497764ceebefa7a5bdfed5/setup.py) against a pinned SHA-256 digest before starting the menu as administrator. Review both first or [use the pinned download directly](installer.md#review-before-running).

1. **Coding first** installs Codex, Claude Code or both under `dev`, with Git and tmux. This is the quickest way to [let an agent plan the rest](#hand-off-to-an-agent).
2. **Server** adds automatic security updates, Fail2ban and choices for Node, PM2, PostgreSQL, a reverse proxy and Cloudflare Tunnel.
3. **Custom** lets you choose each component individually.

Review the plan before confirming. SSH and firewall changes have a separate [login checkpoint](installer.md#protect-your-ssh-access). Keep recovery access available. On a phone, defer SSH changes if you can't test a second session or your IP may change. Reopen the menu later with `sudo --preserve-env=SSH_CONNECTION server-init`.

## Hand off to an agent

Choose **1 · Coding first**. Sign in as `dev` or switch from the admin shell with `sudo -iu dev`. For Codex, run `codex login --device-auth` then `codex`. For Claude Code, run `claude auth login` then `claude`. [Sign-in help](cli.md)

**Ask your agent**

> Set up this server for a Discord bot with PM2 and PostgreSQL. Use `server-init --help` and preview the changes before installation. Explain the plan and give me the admin command to review. Don't apply it.

**The agent previews as `dev`** without sudo. Use `--target pi` instead of `--target vps` for a Raspberry Pi in both commands.

```bash
server-init --target vps --install pm2,postgres --dry-run
```

**You review and run the command in your admin session** if the plan looks right.

```bash
sudo server-init --target vps --install pm2,postgres --apply
```

This prepares PM2 and a local database for `appsvc`. You'll still need to [deploy the bot and save its process](services.md#2-start-one-process). The preview lists requested components. Checks for existing services happen during installation. See [installer options and recovery](installer.md).

## Manual setup

| Machine | First steps | Daily SSH | Administration |
| --- | --- | --- | --- |
| [Cloud VPS](init.md) | Boot with an SSH key and keep the provider console available. The example uses Hetzner. | `ssh vps` | `ssh vps-admin` |
| [Raspberry Pi running Ubuntu Server](pi.md) | Flash a 64-bit image, configure the first user and restrict SSH to your local network. | `ssh pi` | `ssh pi-admin` |

**Already running a server?** Start with the [security review and maintenance checks](security.md). Inventory your current access, backups and services before changing SSH or firewall rules.

## Recommended setup

| What you need | Guide | Network access |
| --- | --- | --- |
| SSH and host security | [UFW and unattended upgrades](init.md#4-limit-inbound-traffic), [Fail2ban](security.md#optional-fail2ban) | TCP 22 from trusted sources |
| Interactive coding | [Codex CLI with ChatGPT, Claude Code or both, plus tmux](cli.md) | SSH only |
| Discord bots, APIs, workers and web apps | [Node.js and PM2](services.md) | No additional ports |
| A database for your app | [PostgreSQL with local authentication and backups](postgres.md) | Unix socket only |
| Private development preview | [SSH port forwarding](hosting.md#private-preview) | SSH only |
| Public websites on a VPS | [Caddy with automatic HTTPS](hosting.md#caddy) or [Nginx and Certbot](hosting.md#nginx-and-certbot) | TCP 80 and 443 |
| Private dashboards, including on a home Pi | [Cloudflare Tunnel with Access](hosting.md#cloudflare-tunnel) | Outbound tunnel, no inbound web ports |

For a coding machine, finish the host setup and install your preferred CLI. For a bot, add PM2 and optionally PostgreSQL. A Discord Gateway bot connects out to Discord. Only add web hosting if you need an inbound endpoint.

Keep administration (`deploy`), interactive development (`dev`) and running services (`appsvc`) separate. Updating this repo makes no changes to an existing machine.
