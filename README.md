# Server Init

Set up **Ubuntu Server 24.04 LTS** for coding over SSH and running applications. These are manual playbooks. Pick your machine, work through the checkpoints and add only the services you need.

## Start here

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
