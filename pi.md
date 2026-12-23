# Raspberry Pi with Ubuntu Server

Start here for a fresh **64-bit Ubuntu Server 24.04 LTS** install on a compatible Raspberry Pi. These steps use the Pi image of Ubuntu, Bash and systemd. For an existing machine, read the [security checklist](security.md) first.

## 1. Prepare the Pi

Check your model against [Ubuntu's Raspberry Pi images](https://ubuntu.com/download/raspberry-pi). Use a reliable power supply and wired Ethernet for first boot if available. For a database or a busy app, prefer an SSD and plan off-device backups. [Claude Code](https://code.claude.com/docs/en/setup) lists at least 4 GB of RAM. Both Claude Code and [Codex](https://github.com/openai/codex) offer Linux ARM64 binaries.

On **your computer**, generate two passphrase-protected keys or use existing ones and adjust the filenames. Never overwrite a key you use.

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/pi_admin
ssh-keygen -t ed25519 -f ~/.ssh/pi_dev
cat ~/.ssh/pi_admin.pub
cat ~/.ssh/pi_dev.pub
```

1. Use [Raspberry Pi Imager](https://ubuntu.com/tutorials/how-to-install-ubuntu-on-your-raspberry-pi) to select your device, **Ubuntu Server 24.04 LTS (64-bit)** and the correct storage device. Writing the image erases that device.
2. In customization, set a hostname, create the admin user `deploy` with a strong local recovery password, enable SSH and select public-key authentication with **only** `pi_admin.pub`. Configure Wi-Fi if needed. If your image doesn't offer customization, use the local console to complete first boot, create a sudo-capable `deploy` account and install the admin public key before proceeding.
3. Boot on a trusted network. Allow first-boot setup to finish. Find the Pi's IPv4 address in your router's DHCP leases. Reserve it so it stays stable. Also reserve the address of the computer you use to administer it if restricting access to that one IP.
4. Keep a monitor and keyboard available for recovery. Leave router port forwarding off for this host. Check that the router blocks unsolicited inbound IPv6 too. For access away from home, connect to your home VPN first and explicitly allow its source range in UFW if needed.

## 2. Connect over the LAN

Add these entries near the top of **your computer's** `~/.ssh/config`. Replace both example addresses with the Pi's actual address. The separate aliases let you manage a Pi and VPS from the same computer.

```sshconfig
Host pi-admin
    HostName 192.168.1.50
    User deploy
    IdentityFile ~/.ssh/pi_admin

Host pi
    HostName 192.168.1.50
    User dev
    IdentityFile ~/.ssh/pi_dev

Host pi pi-admin
    IdentitiesOnly yes
    ForwardAgent no
    ServerAliveInterval 30
    ServerAliveCountMax 3
```

Check the Ed25519 fingerprint at the Pi's local console with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` before accepting it on your computer.

```bash
ssh -S none -o PreferredAuthentications=publickey pi-admin
```

On the **Pi**, verify the account, architecture, sudo access and recovery password. Expect `deploy`, `arm64` and `root` respectively. Keep this session open.

```bash
cloud-init status --wait
whoami
dpkg --print-architecture
sudo -v && sudo id -un
sudo -l
```

Check for passwordless sudo grants. If present, set and test a local password with `sudo passwd deploy` and check the physical console login before changing any sudo policy. Keep admin work separate from coding.

## 3. Add the coding account

Run on the Pi as `deploy`. Skip the account creation on an existing install and inspect any existing keys before changing them.

```bash
sudo apt update && sudo apt upgrade
sudo apt install openssh-server ufw unattended-upgrades ca-certificates curl git tmux nano less
sudo adduser --disabled-password --gecos "" dev
sudo chmod 700 /home/deploy /home/dev
sudo install -d -m 700 -o dev -g dev /home/dev/.ssh
```

From a **second local terminal**, display the development key fingerprint and copy only the public key line.

```bash
ssh-keygen -lf ~/.ssh/pi_dev.pub
cat ~/.ssh/pi_dev.pub
```

On the **Pi**, run the following block and paste the full `pi_dev.pub` line when prompted. Verify the displayed fingerprint matches the local one before proceeding.

```bash
read -r -p "Paste pi_dev.pub: " dev_key &&
printf '%s\n' "$dev_key" | ssh-keygen -lf -
```

```bash
printf '%s\n' "$dev_key" | sudo -u dev tee -a /home/dev/.ssh/authorized_keys >/dev/null
sudo chmod 600 /home/dev/.ssh/authorized_keys
unset dev_key
```

**Checkpoint on your computer** — Both commands must succeed. Expect `root` from sudo and `dev` without the sudo group from the second command. Keep the original admin session open.

```bash
ssh -S none -o PreferredAuthentications=publickey -t pi-admin 'sudo -v && sudo id -un'
ssh -S none -o PreferredAuthentications=publickey pi id
```

## 4. Secure the host and add tools

Go directly to [step 3 of the shared guide](init.md#3-require-public-keys). Skip the VPS root login and account creation. Use **`pi-admin`** for admin work and **`pi`** for coding. Repeat the Pi checkpoint above after each change. Use only the **Pi firewall** block in step 4.

After updates, [install your coding tools](cli.md), then add [PM2](services.md) and [PostgreSQL](postgres.md) if needed. Use [SSH preview](hosting.md#private-preview) on your LAN or [Cloudflare Tunnel with Access](hosting.md#cloudflare-tunnel) for a remote dashboard. Avoid forwarding SSH, database or application ports through the router.

Check `df -h /` and `free -h` regularly, rotate logs and back up important data to another device. Shut down with `sudo poweroff` before removing power.
