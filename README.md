# Server Init

Set up **Ubuntu Server 24.04 LTS** on a cloud VPS or Raspberry Pi for coding over SSH and running apps. Use the interactive installer, let a coding agent preview a plan, or follow the individual guides.

## Quick start

On a **fresh** amd64 or arm64 machine, connect over SSH as root or an administrator with sudo. Keep recovery access available. This command downloads a [pinned installer](https://github.com/mattbrc/server-init/blob/39e0d4d444722fe2c0cec619b26d893094d4245c/setup.py) to a temporary file and runs it with administrator privileges. Review the code first. You'll need Bash, curl, sudo and Python 3.

```bash
(f=$(mktemp) && trap 'rm -f "$f"' EXIT && curl -fsSL https://raw.githubusercontent.com/mattbrc/server-init/39e0d4d444722fe2c0cec619b26d893094d4245c/setup.py -o "$f" && sudo --preserve-env=SSH_CONNECTION /usr/bin/python3 -I "$f")
```

1. **Coding first** installs Codex, Claude Code or both under `dev`, with Git and tmux. This is the quickest way to [let an agent plan the rest](installer.md#hand-off-to-an-agent).
2. **Server** adds automatic security updates, Fail2ban and choices for Node, PM2, PostgreSQL, a reverse proxy and Cloudflare Tunnel.
3. **Custom** lets you choose each component individually.

Review the plan before confirming. SSH and firewall changes have a separate [login checkpoint](installer.md#protect-your-ssh-access). Agent sign-in, app deployment and domain setup stay manual. Rerun the menu with `sudo --preserve-env=SSH_CONNECTION server-init`.

See [installer options and recovery](installer.md) for unattended commands, reruns and troubleshooting.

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
