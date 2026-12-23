# Security review and ongoing checks

This reviews the original [setup guide at 5e1a387](https://github.com/mattbrc/server-init/blob/5e1a387/init.md). The table describes risks in those instructions. Only checks on your machine can establish its current state.

## What to address first

| Priority | Original instructions | Action |
| --- | --- | --- |
| High | SSH password login stayed on. A late `99-hardening.conf` could lose to cloud-init. The login test could silently use a password. | [Test key-only access, inspect effective settings and reload safely](init.md#3-require-public-keys). Check root and keyboard-interactive login too. |
| High | A sudo-capable account was used for development. Installation scripts and npm packages ran as root. | Keep an admin login, a non-sudo coding login and separate app ownership. Running project code grants it the user's access. Use a separate VPS for sensitive production workloads. |
| High | The guide printed the admin password, trusted unverified `ssh-keyscan` output and suggested a passphrase-free GitHub account key. | Change any exposed password. Review and revoke unused keys and tokens. Verify host fingerprints independently and use [repo-scoped keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys) with minimal access. |
| Medium | HTTP and HTTPS were opened on every host. | Review both firewalls and actual listeners, including IPv6. Keep only required ports. Bind backends to loopback. |
| Medium | [Node 20 reached end of life](https://nodejs.org/en/about/previous-releases). The guide assumed all updates and monitoring worked. | Test a supported LTS release, check APT timers and logs, and schedule non-APT updates. Verify alerts reach a real recipient. |
| Medium | No restore test, service recovery check, disk budget or token rotation plan. | Back up application state off the machine. Rehearse recovery and check the service after reboot. Rotate secrets after suspected exposure. |

The new baseline leaves kernel networking defaults alone. Strict reverse-path filtering, shortened TCP retries and blanket IPv6 changes need network-specific testing. A rootkit scanner baseline taken on an unknown machine cannot establish that it's clean. Avoid weakening a package's updater settings. Measure memory pressure before adding swap and check for existing swap and fstab entries first.

## Inspect an existing host

Keep a working session and recovery path. Start with these read-only checks as your current administrator. Review locally and redact usernames, addresses, secrets and logs before sharing.

```bash
cat /etc/os-release
getent group sudo
sudo sshd -t
sudo sshd -T | grep -E '^(port|permitrootlogin|passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication|authenticationmethods|allowusers|allowagentforwarding) '
sudo ls -l /etc/ssh/sshd_config.d/
sudo ss -lntup
sudo ufw status numbered
systemctl --failed
systemctl list-timers 'apt-daily*'
sudo journalctl -u ssh --since yesterday --no-pager -n 50
df -h /
free -h
swapon --show
```

1. Inventory users, authorized keys, sudo rules, scheduled tasks, services and domains. Check the provider firewall or your home router separately. Watch for [Docker-published ports that bypass UFW](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw). Check public reachability from a different network for each expected service.
2. Back up data and configuration. Keep an open admin shell and independently test a second key-only login. If the old setup used `deploy`, preserve its working key and any other required accounts. Adapt `AllowUsers` and the SSH port to the actual machine. Inspect `Match` overrides with `sshd -T -C` as in [init.md](init.md).
3. Change one layer at a time. Review existing snippets, including any old `99-hardening.conf`. Some directives such as `AllowUsers` accumulate across files. Retest new connections after each change. Avoid resetting UFW, overwriting authorized keys or closing ports still used by an app.
4. Move services and tokens deliberately. Verify replacements before retiring old processes, credentials, service units or firewall exceptions. Deleting instructions from a repository does not uninstall software.

## Optional Fail2ban

Useful for reducing repeated SSH attempts on an Internet-facing login. A source-restricted firewall and key-only SSH take priority. A ban can block an entire shared office or VPN address. Keep console access available.

On Ubuntu 24.04 using the system journal, install a small jail override. Inspect existing `jail.local` and `jail.d` settings before using this example. Adjust `port` if needed.

```bash
sudo apt install fail2ban python3-systemd
sudo tee /etc/fail2ban/jail.d/sshd.local >/dev/null <<'EOF'
[sshd]
enabled = true
backend = systemd
port = 22
findtime = 10m
maxretry = 5
bantime = 15m
EOF
sudo fail2ban-client -t
```

After the configuration test passes, verify the jail itself.

```bash
sudo systemctl enable fail2ban
sudo systemctl restart fail2ban
sudo fail2ban-client status sshd
sudo journalctl -u fail2ban -n 30 --no-pager
```

To recover from a mistaken ban, use the console or a working session and replace the example address in `sudo fail2ban-client set sshd unbanip 203.0.113.25`.

## Maintenance routine

- **Continuously** — Alert off-host on service failures, repeated restarts, disk usage and sustained memory pressure. Test delivery. A running process can still be unhealthy, so check an actual HTTPS response or bot heartbeat. Keep logs bounded and avoid logging tokens or user messages.
- **Daily or after important changes** — Encrypt off-host backups of application data, database exports and configuration. Store recovery keys separately. Limit access to snapshots, home directories, PM2 dumps, private keys and credentials. Keep a list of secrets to reissue.
- **Weekly** — Review `sudo apt update`, `apt list --upgradable`, `/var/log/unattended-upgrades/` and `/var/run/reboot-required`. Apply pending fixes promptly. Check third-party repos, CLI versions, Node, PM2 and app dependencies separately. Review `sudo journalctl -p err --since "7 days ago"` and `sudo journalctl --disk-usage`.
- **After restarts** — Verify a fresh SSH login, [database access](postgres.md) if installed, `systemctl --failed`, UFW, listening ports, the PM2 unit and any proxy or tunnel. Confirm the bot or app actually responds.
- **Quarterly and before risky changes** — Restore onto an isolated server and test with non-production credentials. Record recovery time, review access and revoke stale tokens. Never run two restored copies of a live bot against the same account by accident.
