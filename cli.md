# Use a coding agent over SSH

**Already used the [installer](installer.md)?** Skip the downloads below. Log in as `dev` or use `sudo -iu dev`, then run `codex login --device-auth` or `claude auth login`. See [daily workflow](#daily-workflow) and the [agent handoff](installer.md#hand-off-to-an-agent).

After [VPS setup](init.md) or [Pi setup](pi.md), run `ssh vps` or `ssh pi` on your computer. In the local SSH commands below, replace `vps` with `pi` for a Raspberry Pi. Confirm `whoami` prints `dev` on the server. Pick either installer below or run both. Each installs a terminal CLI for this user. You can skip Node.js, PM2 and web hosting entirely.

On the server, prepare a private workspace. Ubuntu's default Bash login profile adds `~/.local/bin` when it exists. The export also covers this session.

```bash
umask 077
mkdir -p ~/.local/bin ~/projects ~/installers
export PATH="$HOME/.local/bin:$PATH"
cd ~/projects
```

Download and inspect each installer before running it. Quit `less` with `q`. Run the next block only if you trust the source and download completed. Never run these installers or agents with sudo.

## Codex CLI with ChatGPT

Use the [standalone Linux installer](https://developers.openai.com/codex/cli/).

```bash
curl -fsSL https://chatgpt.com/codex/install.sh -o ~/installers/codex.sh &&
less ~/installers/codex.sh
```

```bash
sh ~/installers/codex.sh
codex --version
codex login --device-auth
```

Open the URL on your own computer, sign in with ChatGPT and enter the one-time code from your SSH terminal. Only enter a code from a login you started. You may need to enable device code login in your ChatGPT security settings or ask your workspace admin.

If device login is unavailable, use the [SSH callback fallback](https://developers.openai.com/codex/auth/). From a new **local** terminal, run the following and then run `codex login` in the resulting remote shell. Open the displayed link locally and keep that SSH connection open through sign-in. Port 1455 stays private.

```bash
ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:1455:localhost:1455 vps
```

Back on the server, check `codex login status`. Run `codex logout` to remove the saved login.

## Claude Code

Use the [native Linux installer](https://code.claude.com/docs/en/setup).

```bash
curl -fsSL https://claude.ai/install.sh -o ~/installers/claude.sh &&
less ~/installers/claude.sh
```

```bash
bash ~/installers/claude.sh
claude --version
claude auth login
```

Open the [sign-in link](https://code.claude.com/docs/en/authentication) in your local browser. Copy the URL from the terminal if the remote clipboard isn't available. If the browser gives you a code, paste it back into the waiting CLI prompt. Check `claude auth status`. Use `claude auth logout` to sign out.

## Daily workflow

From your computer, start or reattach to a persistent terminal. This survives an SSH disconnect while the server and tmux session keep running.

```bash
ssh -t vps 'tmux new-session -A -s work'
```

Inside tmux, change to one trusted repo, then run `codex` or `claude`. For a new project, try the following.

```bash
mkdir -p ~/projects/demo && cd ~/projects/demo && git init
codex
```

Detach with **Ctrl-b**, then **d**. Use the same SSH command to return. For a second agent, use another tmux session or window. Avoid having both edit the same files at once.

- If the shell can't find an executable, reconnect, check `echo "$PATH"` and `type -a codex` or `type -a claude`. Follow any PATH instruction from the installer. Restart old tmux sessions after saving work if they retain an old PATH.
- Keep permission prompts and sandbox protections on. Review project instructions, tool integrations and shell commands before approving them. Check `git diff` and `git status` before deploying.
- Treat the whole `dev` account as sensitive. Tools running under the same account can potentially access both agents' saved credentials, SSH keys on the server and other projects. Use separate accounts or hosts for different trust levels. Keep production tokens in the [service account](services.md).

## Optional GitHub access

Clone public repos over HTTPS. For one private repository, generate a dedicated passphrase-protected key as `dev` and add its **public** half under that repository's **Settings → Deploy keys**. Leave write access off unless needed. Compare GitHub's displayed host key with its [published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before accepting it.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/project_github
cat ~/.ssh/project_github.pub
```

After adding the key, replace `OWNER/REPO` and clone with a repository-specific identity.

```bash
cd ~/projects
git clone -c core.sshCommand="ssh -i $HOME/.ssh/project_github -o IdentitiesOnly=yes" git@github.com:OWNER/REPO.git
```
