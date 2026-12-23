# Keep an app running with PM2

**Already installed PM2 through [Server Init](installer.md)?** Run `sudo -iu appsvc` and start at [step 2](#2-start-one-process). After adding your app run `pm2 save`. Log rotation and the startup unit are already set up, so skip steps 3 and 4.

Optional. [PM2](https://pm2.keymetrics.io/docs/usage/quick-start/) supervises long-running processes such as Discord bots, queue workers, APIs and web apps. Use a systemd timer or cron for a job meant to run once and exit. A process that exits normally can otherwise restart in a loop.

## 1. Create a service account

From `ssh vps-admin` or `ssh pi-admin`, create a local account without sudo or SSH access. Run a separate account and PM2 daemon for unrelated trust levels. Processes sharing one account can read one another's files.

```bash
sudo apt install libatomic1
sudo adduser --disabled-password --gecos "" appsvc
sudo chmod 700 /home/appsvc
sudo -iu appsvc
```

Check `whoami` prints `appsvc`. Use [nvm](https://github.com/nvm-sh/nvm) to install the current [Node.js LTS](https://nodejs.org/en/about/previous-releases) as this user. Check your app's supported major versions first. If it needs a specific supported release, replace `--lts` with that major. The same Node setup also works separately under `dev` for development.

```bash
umask 077
git clone --depth 1 --branch v0.42.0 https://github.com/nvm-sh/nvm.git ~/.nvm
```

Append the following once to the service account's Bash startup file and load nvm now.

```bash
cat >> ~/.bashrc <<'EOF'
export NVM_DIR="$HOME/.nvm"
. "$NVM_DIR/nvm.sh"
EOF
export NVM_DIR="$HOME/.nvm"
. "$NVM_DIR/nvm.sh"
nvm install --lts && node -v && npm -v
```

Check both versions printed successfully before continuing. Some minimal Ubuntu images need the `libatomic1` package above for Node to start.

```bash
nvm alias default "$(node -v)"
npm install --global pm2
pm2 --version
```

If your app needs [PostgreSQL](postgres.md), you can set it up now from a second admin session.

## 2. Start one process

For a quick test, run this **loopback-only** example as `appsvc`. It deliberately serves only a fixed response. Use it to verify [hosting](hosting.md) before deploying an actual app.

```bash
mkdir -p ~/apps/demo && cd ~/apps/demo
cat > server.cjs <<'EOF'
const http = require('node:http')
http.createServer((req, res) => {
  res.writeHead(200, {'Content-Type': 'text/plain'})
  res.end('Server is running\n')
}).listen(3000, '127.0.0.1')
EOF
pm2 start server.cjs --name demo --restart-delay 5000
curl --retry 4 --retry-connrefused -fsS http://127.0.0.1:3000/
```

For a real project, deploy a reviewed release into its own directory under `~/apps` as `appsvc`. For a private repo use a separate [read-only deploy key](cli.md#optional-github-access). Avoid running production straight from a checkout that `dev` can change. Run `npm ci` from the project with its lockfile and any required build steps before adding secrets. Dependency installation can execute project code.

For example, a Discord bot with a `bot.js` entry point and a `DISCORD_TOKEN` variable can use a [Node environment file](https://nodejs.org/api/cli.html#--env-filefile). Store the actual value only in the editor, outside the repo. Restrict Discord permissions and run **one instance** unless the app supports sharding.

```bash
cd ~/apps/my-bot || exit
npm ci
install -d -m 700 ~/.config/my-bot
touch ~/.config/my-bot/bot.env && chmod 600 ~/.config/my-bot/bot.env
nano ~/.config/my-bot/bot.env
```

Save a line like `DISCORD_TOKEN=your_token`, using the name your code reads. Then start it. Keep secret values out of shell history, PM2 arguments, logs and the environment of the PM2 daemon.

```bash
pm2 start bot.js --name my-bot --restart-delay 5000 \
  --node-args="--env-file=$HOME/.config/my-bot/bot.env"
pm2 status
pm2 logs my-bot --lines 50 --nostream
```

A [Gateway bot](https://docs.discord.com/developers/interactions/receiving-and-responding) connects out to Discord. Only set up [hosting](hosting.md) if your application needs an inbound web endpoint. Verify Discord request signatures on HTTP interactions endpoints.

## 3. Rotate logs and save the process list

As `appsvc`, install [pm2-logrotate](https://github.com/keymetrics/pm2-logrotate) once. Check the process list and remove unwanted examples with `pm2 delete demo` before saving. If you want to use the demo for hosting, leave it running.

```bash
pm2 install pm2-logrotate
pm2 set pm2-logrotate:max_size 10M
pm2 set pm2-logrotate:retain 7
pm2 set pm2-logrotate:compress true
pm2 status
pm2 save
```

## 4. Restore after reboot

This example uses a systemd unit running as `appsvc`. It loads that user's default Node installation on every start. Skip `pm2 startup` when using this unit. First, as `appsvc`, stop the manually started daemon **after saving**. This briefly stops all its apps. Return to the `deploy` shell.

```bash
pm2 kill
exit
```

As `deploy`, install the unit once. All commands in it run without root privileges.

```bash
sudo tee /etc/systemd/system/pm2-appsvc.service >/dev/null <<'EOF'
[Unit]
Description=PM2 applications for appsvc
After=network-online.target
Wants=network-online.target

[Service]
Type=forking
User=appsvc
Group=appsvc
WorkingDirectory=/home/appsvc
Environment=HOME=/home/appsvc
Environment=NVM_DIR=/home/appsvc/.nvm
Environment=PM2_HOME=/home/appsvc/.pm2
PIDFile=/home/appsvc/.pm2/pm2.pid
ExecStart=/bin/bash -c '. /home/appsvc/.nvm/nvm.sh && exec pm2 resurrect'
ExecStop=/bin/bash -c '. /home/appsvc/.nvm/nvm.sh && exec pm2 kill'
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
sudo chmod 644 /etc/systemd/system/pm2-appsvc.service
sudo systemd-analyze verify /etc/systemd/system/pm2-appsvc.service
```

If verification succeeds, start the unit and check the actual app. After a planned reboot, check systemd **before** invoking PM2, since PM2 commands can start a missing daemon.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pm2-appsvc
sudo systemctl status pm2-appsvc --no-pager
sudo journalctl -u pm2-appsvc -n 40 --no-pager
```

Expect `active (running)`. Check the demo with `curl -fsS http://127.0.0.1:3000/`, or confirm a real bot responds to a test command.

## Operations

Enter `sudo -iu appsvc` from `vps-admin` or `pi-admin` for PM2 commands. Exit back to `deploy` for systemctl.

| Task | Command as `appsvc` |
| --- | --- |
| Check restarts and memory | `pm2 status` or `pm2 monit` |
| Inspect recent output | `pm2 logs demo --lines 50 --nostream` |
| Pick up code or env-file changes | `pm2 restart demo` |
| Add or remove a service permanently | `pm2 start …` or `pm2 delete demo`, then `pm2 save` |
| Clear the last saved app intentionally | After deleting all apps, use `pm2 save --force` |

Keep a known-good release for rollback. When changing Node versions, install PM2 under the new version, set the nvm default, rebuild dependencies and recreate app entries with the new interpreter. Run `pm2 save` and test `sudo systemctl restart pm2-appsvc` from the admin account during a maintenance window. Check application health and logs again. See [PM2's startup guide](https://pm2.keymetrics.io/docs/usage/startup/) for how saved process lists work.
