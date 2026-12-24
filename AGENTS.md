# Server Init

## Planning a host setup

After **Coding first**, the user signs in to Codex or Claude Code as the unprivileged `dev` account. The installed `server-init` command is available without a checkout.

1. Run `server-init --help`. Determine whether the target is a VPS or an Ubuntu Raspberry Pi. Inspect relevant existing services without reading credentials.
2. Select the minimum components the user needs. Run a preview as `dev`, without sudo. For a Discord bot with PM2 and a local database on a VPS, use `server-init --target vps --install pm2,postgres --dry-run`. Use `--target pi` on the Pi.
3. Explain the accounts, ports, conflicts and any remaining deployment work. A preview describes requested changes. It does not establish that privileged preflight checks will pass.
4. Give the user the exact printed `sudo server-init ... --apply` command to review and run in their separate admin session. Leave sign-in, sensitive prompts and SSH login checks to the user. Keep agents out of the sudo group.

See [the walkthrough](README.md#hand-off-to-an-agent), [installer options](installer.md) and [service operations](services.md).

## Maintaining this repository

Run `python3 -B -m unittest` and `sh -n docs/go` before publishing. When changing the released installer, commit `setup.py` first, then update the revision and SHA-256 in `docs/go` and the matching links and checksum in the guides and Pages site. Only the contents of `docs/` are served by GitHub Pages.
