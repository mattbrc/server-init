# First login and hardening

On a Raspberry Pi, [start with the Pi guide](pi.md) and return at step 3.

Steps 1 and 2 are for a **fresh Hetzner Cloud Ubuntu 24.04 LTS** image using Bash, systemd, TCP 22 and key-based root access. On an existing machine, [review the current setup first](security.md). Stop on errors. Keep the original session open until both new logins pass every check.

## 1. Prepare access on your computer

Have the Hetzner console and [Rescue instructions](https://docs.hetzner.com/cloud/servers/getting-started/rescue-system/) available. Enable MFA on your provider account, save recovery codes and keep a backup of your SSH keys. A browser console may still require a local login password.

Generate two passphrase-protected keys **locally**, or use existing keys and adjust the filenames below. Never overwrite a key you use. Upload only the admin **public** key to Hetzner and select it when creating the server.

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/vps_admin
ssh-keygen -t ed25519 -f ~/.ssh/vps_dev
cat ~/.ssh/vps_admin.pub
cat ~/.ssh/vps_dev.pub
```

If using a [Hetzner Cloud Firewall](https://docs.hetzner.com/cloud/firewalls/faq/), allow inbound TCP 22 **before attaching it**. Limit the source to your stable public IP or VPN range when possible. Include the address families you use. If your address changes often, plan how you'll update the rule from the dashboard. Leave outbound traffic allowed and permit ICMP for network diagnostics and path MTU discovery.

Add these entries once near the top of your **local** `~/.ssh/config`. Replace both example IPs. In a GUI client, create equivalent profiles with the matching private keys and agent forwarding off.

```sshconfig
Host vps-admin
    HostName 203.0.113.10
    User deploy
    IdentityFile ~/.ssh/vps_admin

Host vps
    HostName 203.0.113.10
    User dev
    IdentityFile ~/.ssh/vps_dev

Host vps vps-admin
    IdentitiesOnly yes
    ForwardAgent no
    ServerAliveInterval 30
    ServerAliveCountMax 3
```

Connect from your computer. Verify the host key fingerprint through an independent trusted channel before accepting it. With console access to the installed OS, use `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` for its Ed25519 key. Investigate unexpected changes.

```bash
ssh root@vps-admin
```

## 2. Create separate accounts as root

`deploy` administers the host. Set a strong password interactively for sudo and console recovery. `dev` runs the coding tools without sudo. Only paste the single public key line requested at each prompt. Keep all private keys on your computer.

```bash
apt update && apt upgrade
apt install sudo openssh-server ufw unattended-upgrades ca-certificates curl git tmux nano less
adduser deploy
usermod -aG sudo deploy
adduser --disabled-password --gecos "" dev
chmod 700 /home/deploy /home/dev
```

Run this block, then paste the two public keys when prompted. It refuses to replace existing key files.

```bash
install_login_key() {
    local account="$1" keyfile="/home/$1/.ssh/authorized_keys" public_key
    if [ -e "$keyfile" ]; then echo "Inspect $keyfile first"; return 1; fi
    read -r -p "Paste the $2.pub line for $account: " public_key || return 1
    printf '%s\n' "$public_key" | ssh-keygen -lf - || return 1
    install -d -m 700 -o "$account" -g "$account" "/home/$account/.ssh" &&
    install -m 600 -o "$account" -g "$account" /dev/null "$keyfile" &&
    printf '%s\n' "$public_key" > "$keyfile"
}
install_login_key deploy vps_admin && install_login_key dev vps_dev
```

**Checkpoint on your computer** — Open separate terminals. Both commands must succeed using keys. The first should prompt for the `deploy` sudo password. The second should show `dev` with no `sudo` group. Keep a working admin shell open with `ssh vps-admin`.

```bash
ssh -S none -o PreferredAuthentications=publickey -t vps-admin 'sudo -v && sudo id -un'
ssh -S none -o PreferredAuthentications=publickey vps id
```

## 3. Require public keys

From here use **`vps-admin`** on a VPS or **`pi-admin`** on a Pi. Repeat the checkpoint commands from your own setup path. Check existing snippets first. [Ubuntu's OpenSSH configuration](https://ubuntu.com/server/docs/how-to/security/openssh-server/) normally takes the first value for most settings. Use an early file and check the effective result. Stop if the file exists or the machine requires other login accounts.

```bash
sudo ls -la /etc/ssh/sshd_config.d/
```

If clear, add the following. Local TCP forwarding lets you preview apps and complete browser sign-in through SSH.

```bash
sudo tee /etc/ssh/sshd_config.d/00-server-init.conf >/dev/null <<'EOF'
PermitRootLogin no
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
AllowUsers deploy dev
AllowAgentForwarding no
AllowTcpForwarding local
X11Forwarding no
EOF
sudo chmod 644 /etc/ssh/sshd_config.d/00-server-init.conf
```

Validate before reloading. Check all three accounts for `permitrootlogin no`, `authenticationmethods publickey`, both password and keyboard-interactive set to `no`, and exactly the two intended users. Resolve any conflicts, including `Match` rules, first.

```bash
sudo sshd -t
client_ip=${SSH_CONNECTION%% *}
for account in deploy dev root; do
    echo "Checking $account"
    sudo sshd -T -C "user=$account,addr=$client_ip,host=$client_ip" |
        grep -E '^(permitrootlogin|authenticationmethods|pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|allowusers|allowtcpforwarding|allowagentforwarding) '
done
```

```bash
sudo sshd -t && sudo systemctl reload ssh
```

**Repeat both checkpoint commands in fresh terminals** using the [Pi](pi.md#3-add-the-coding-account) or [VPS](#2-create-separate-accounts-as-root) instructions. If either fails, use the existing admin session to move the new file aside, validate and reload. Fix the issue before continuing.

```bash
# Recovery only
sudo mv /etc/ssh/sshd_config.d/00-server-init.conf /etc/ssh/00-server-init.conf.disabled &&
sudo sshd -t && sudo systemctl reload ssh
```

## 4. Limit inbound traffic

Check `IPV6=yes` in `/etc/default/ufw` and confirm the connection's last field is `22`. If either differs, resolve that before enabling [UFW](https://ubuntu.com/server/docs/how-to/security/firewalls/). Review any existing rules. Changing defaults preserves existing exceptions.

```bash
echo "$SSH_CONNECTION"
grep '^IPV6=' /etc/default/ufw
sudo ufw show added
```

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
```

Choose **one** of the next two rules before enabling UFW.

### VPS firewall

Allow the SSH port on the host. Keep the source restriction in your provider firewall. Without a provider firewall this rule permits SSH from anywhere. For a stable admin address you can use the source-specific rule below instead.

```bash
sudo ufw allow 22/tcp
```

### Pi firewall

In the original SSH session on the Pi, confirm the first field of `SSH_CONNECTION` is your trusted computer's LAN address. This example allows only that computer. Reserve its address in DHCP or add an explicit rule for your own trusted subnet. Repeat for other trusted addresses before switching networks. Never use the Pi's own address as the source.

```bash
admin_ip=${SSH_CONNECTION%% *}
printf 'Admin source is %s\n' "$admin_ip"
```

```bash
sudo ufw allow from "$admin_ip" to any port 22 proto tcp
```

### Both machines

Check `sudo ufw show added` first. Confirm the intended SSH rule is present and there are no broader exceptions on the Pi. Only then enable UFW.

```bash
sudo ufw enable
sudo ufw status verbose
```

Test both logins again before closing the original session. Check IPv4 and IPv6 rules. A Pi rule for one IPv4 address deliberately leaves inbound IPv6 SSH blocked. If locked out, use the provider console or a keyboard and monitor on the Pi. Restore the correct SSH rule for your computer's current address and check the provider firewall if applicable. Leave web ports closed until [publishing an app](hosting.md).

## 5. Verify security updates

Choose **Yes** if prompted. [Unattended upgrades](https://ubuntu.com/server/docs/how-to/software/automatic-updates/) cover allowed APT origins. Check that periodic package list updates and unattended upgrades are enabled and both timers have a next run.

```bash
sudo dpkg-reconfigure --priority=low unattended-upgrades
apt-config dump | grep 'APT::Periodic'
systemctl list-timers 'apt-daily*'
sudo unattended-upgrade --dry-run --verbose
test ! -f /var/run/reboot-required || cat /var/run/reboot-required
```

If a reboot is required, schedule it after checking recovery access. Run `sudo reboot` and verify both logins once the machine returns.

Next, [install the terminal agent](cli.md) as `dev`. Add [Fail2ban](security.md#optional-fail2ban) for exposed SSH and schedule [backups and maintenance](security.md#maintenance-routine).
