#!/usr/bin/python3 -I
"""Server Init — interactive setup or explicit, preview-first automation."""
import argparse
import fcntl
import ipaddress
import os
from pathlib import Path
import platform
import pwd
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

DOCS = "https://github.com/mattbrc/server-init/blob/main/"
COMMAND = Path("/usr/local/bin/server-init")
STATE = Path("/var/lib/server-init")
UNIT_DIR = Path("/etc/systemd/system")
SSH_FILE = Path("/etc/ssh/sshd_config.d/00-server-init.conf")
BASE = "sudo ca-certificates curl git tmux nano less openssh-client"
OPTIONS = {
    "updates": "Automatic Ubuntu security updates",
    "fail2ban": "Fail2ban for SSH on port 22",
    "codex": "Codex CLI for dev",
    "claude": "Claude Code for dev",
    "node": "Node.js LTS for dev",
    "pm2": "Node.js LTS, PM2, reboot recovery and log rotation for appsvc",
    "postgres": "New local PostgreSQL 16 database myapp owned by appsvc",
    "caddy": "Caddy (disabled until you configure a domain)",
    "nginx": "Nginx and Certbot (disabled until configured)",
    "cloudflared": "Cloudflare Tunnel connector (no credentials or route)",
}
DEV = {"node", "codex", "claude"}
WEB = {"caddy", "nginx"}
ADMIN_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*args, user=None, capture=False, data=None, check=True):
    cmd = list(map(str, args))
    if user:
        home = pwd.getpwnam(user).pw_dir
        cmd = ["runuser", "-u", user, "--", "env", "-i", f"HOME={home}",
               f"USER={user}", f"LOGNAME={user}", "SHELL=/bin/bash", "LANG=C.UTF-8",
               f"PATH={home}/.local/bin:/usr/local/bin:/usr/bin:/bin", *cmd]
    return subprocess.run(cmd, check=check, text=True, input=data,
                          cwd=home if user else "/", capture_output=capture)


def output(*args):
    return run(*args, capture=True).stdout.strip()


def config(path, content):
    """Never silently replace a machine's existing configuration."""
    path = Path(path)
    if os.path.lexists(path):
        require(not path.is_symlink() and path.is_file() and path.read_text() == content,
                f"Review existing {path} before continuing. Nothing overwritten.")
        return
    with path.open("x") as f:
        os.fchmod(f.fileno(), 0o644)
        f.write(content)


def choose(question, choices, default):
    while True:
        response = input(f"{question} [{default}] ").strip().lower() or default
        if response in choices:
            return response
        print("Choose one of", ", ".join(choices))


def yes(question, default="n"):
    return choose(question + " (y/n)", ("y", "n"), default) == "y"


def ssh_session():
    fields = os.environ.get("SSH_CONNECTION", "").split()
    if len(fields) != 4 or fields[-1] != "22":
        return None
    try:
        return str(ipaddress.ip_address(fields[0]))
    except ValueError:
        return None


def wizard():
    model = Path("/proc/device-tree/model")
    pi = model.exists() and b"Raspberry Pi" in model.read_bytes()
    print("\nServer Init  |  Ubuntu Server 24.04 LTS\n")
    target = choose("Machine (pi/vps)", ("pi", "vps"), "pi" if pi else "vps")
    print("\n  1  Coding first    CLI tools and tmux")
    print("  2  Server          Coding, security updates, Fail2ban and optional services")
    print("  3  Custom          Pick individual components\n")
    preset = choose("Setup", ("1", "2", "3"), "1")
    items = set()
    if preset == "3":
        for name, label in OPTIONS.items():
            if name == "nginx" and "caddy" in items:
                continue
            if yes(label):
                items.add(name)
    else:
        agent = choose("Agent (codex/claude/both/none)", ("codex", "claude", "both", "none"), "codex")
        if agent != "none":
            items.update(["codex", "claude"] if agent == "both" else [agent])
        if preset == "2":
            items.update(["updates", "fail2ban"])
            for name in ("node", "pm2", "postgres", "cloudflared"):
                if yes(OPTIONS[name]):
                    items.add(name)
            proxy = choose("Direct web hosting (none/caddy/nginx)", ("none", "caddy", "nginx"), "none")
            if proxy != "none":
                items.add(proxy)
    source = ssh_session()
    harden = False
    if source and not SSH_FILE.exists():
        harden = yes("Set up deploy + dev, key-only SSH and UFW with login checks",
                     "y" if preset == "2" else "n")
    elif source:
        print("Existing SSH hardening file detected. Leaving SSH and UFW unchanged.")
    else:
        print("No SSH session on TCP 22 detected. SSH and UFW setup stays manual.")
    return target, items, harden


def parse(argv):
    p = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Agent workflow after Coding first
  As dev, preview the plan without sudo. For a Discord bot with a local database:
    server-init --target vps --install pm2,postgres --dry-run
  Use --target pi on a Raspberry Pi. Explain the plan and give the user the
  printed admin command to run separately. Leave --apply to the administrator.
  A preview does not check existing services or change SSH and firewall rules.
  https://github.com/mattbrc/server-init#hand-off-to-an-agent""")
    p.add_argument("--target", choices=("pi", "vps"))
    p.add_argument("--install", help="Comma-separated names: base, " + ", ".join(OPTIONS))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Execute the explicit plan as root")
    mode.add_argument("--dry-run", action="store_true", help="Print the plan only (default for flags)")
    a = p.parse_args(argv)
    interactive = not argv
    if interactive:
        require(sys.stdin.isatty(), "Use a terminal or pass --target and --install.")
        target, items, harden = wizard()
    else:
        if not a.target or not a.install:
            p.error("provide both --target and --install, or run without flags for the menu")
        target, harden = a.target, False
        items = {x.strip() for x in a.install.split(",")} - {"base"}
        if not items <= OPTIONS.keys():
            p.error("invalid component list, see --help")
    if WEB <= items:
        p.error("choose either caddy or nginx")
    return target, items, harden, interactive, a.apply


def plan(target, items, harden, interactive):
    print(f"\nPlan for {target}  |  Ubuntu Server 24.04 LTS")
    print("  + Base tools (tmux, Git, curl, SSH client, editor) and /usr/local/bin/server-init")
    if items & DEV or harden:
        print("  + Unprivileged dev account if missing")
    if items & {"pm2", "postgres"}:
        print("  + Unprivileged appsvc account if missing")
    for name, desc in OPTIONS.items():
        if name in items:
            print("  +", desc)
    if harden:
        source = ssh_session() if target == "pi" else "any source (limit at provider)"
        print("  + Interactive deploy account, disable root/password SSH, allow only deploy + dev")
        print(f"  + UFW deny inbound except TCP 22 from {source}")
    else:
        print("  SSH access and firewall rules stay unchanged.")
    print("  No reboot, agent sign-in, DNS changes or public web ports.")
    if interactive:
        return
    names = ",".join(k for k in OPTIONS if k in items) or "base"
    command = "server-init" if COMMAND.is_file() else "python3 -I " + shlex.quote(str(Path(__file__).resolve()))
    print(f"\nFor the administrator to review and run separately:\nsudo {command} --target {target} --install {names} --apply")


def installed(package):
    result = run("dpkg-query", "-W", "-f=${Status}", package, capture=True, check=False)
    return result.stdout.strip() == "install ok installed"


def account(name):
    try:
        entry = pwd.getpwnam(name)
    except KeyError:
        return False
    require(entry.pw_uid >= 1000 and entry.pw_dir == f"/home/{name}" and
            Path(entry.pw_dir).is_dir() and not Path(entry.pw_dir).is_symlink() and
            Path(entry.pw_dir).stat().st_uid == entry.pw_uid, f"Unexpected account or home for {name}")
    groups = set(output("id", "-nG", name).split())
    if name == "deploy":
        require("sudo" in groups, "Existing deploy must be a sudo administrator.")
    else:
        require(not groups & {"sudo", "root", "docker", "lxd", "disk", "incus-admin"},
                f"Refusing privileged {name} account.")
    return True


def ensure_user(name):
    if not account(name):
        require(not os.path.lexists(f"/home/{name}"), f"Review existing /home/{name} first")
        run("adduser", "--disabled-password", "--gecos", "", name)
        if name == "deploy":
            run("usermod", "-aG", "sudo", name)
        run("chmod", "700", f"/home/{name}")


def preflight(items, harden):
    os_info = platform.freedesktop_os_release()
    require((os_info.get("ID"), os_info.get("VERSION_ID")) == ("ubuntu", "24.04"),
            "Installation requires Ubuntu Server 24.04 LTS.")
    require(platform.machine() in ("x86_64", "aarch64"), "Use amd64 or arm64.")
    require(Path("/run/systemd/system").is_dir(), "Boot Ubuntu with systemd first.")
    if items & DEV or harden:
        account("dev")
    if items & {"pm2", "postgres"}:
        account("appsvc")
    if harden:
        account("deploy")
        require(ssh_session() and not os.path.lexists(SSH_FILE),
                "Use a fresh SSH session on port 22 without a previous hardening file.")
    if "fail2ban" in items and os.environ.get("SSH_CONNECTION"):
        require(ssh_session(), "The Fail2ban preset is for standard SSH on port 22 only.")
    if "postgres" in items and not (STATE / "postgres").exists():
        require(not installed("postgresql") and not Path("/etc/postgresql").exists()
                and not Path("/var/lib/postgresql").exists(),
                "PostgreSQL already present. Omit postgres and inspect the cluster manually.")
    for name in items & WEB:
        other = (WEB - {name}).pop()
        require(not installed(other) and not installed("apache2"),
                "An existing web server needs manual configuration.")
    if "pm2" in items and not (STATE / "pm2").exists():
        require(not Path("/home/appsvc/.pm2").exists(),
                "Existing PM2 state found. Follow services.md without replacing it.")


def apt(*packages):
    run("apt-get", "-o", "DPkg::Lock::Timeout=120", "install", "-y", *packages)


def save_command():
    content = Path(__file__).read_bytes()
    if os.path.lexists(COMMAND):
        require(COMMAND.is_file() and not COMMAND.is_symlink() and
                (COMMAND.read_bytes() == content or (STATE / "command").exists()),
                f"Unmanaged command already at {COMMAND}")
        if COMMAND.read_bytes() == content:
            return
    with tempfile.NamedTemporaryFile(dir=COMMAND.parent, delete=False) as f:
        f.write(content)
        os.fchmod(f.fileno(), 0o755)
    os.replace(f.name, COMMAND)
    (STATE / "command").touch()


def configure_updates():
    apt("unattended-upgrades")
    config("/etc/apt/apt.conf.d/52server-init-periodic",
           'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n')
    run("systemctl", "enable", "--now", "apt-daily.timer", "apt-daily-upgrade.timer")


def configure_fail2ban():
    apt("fail2ban", "python3-systemd")
    config("/etc/fail2ban/jail.d/sshd.local", """[sshd]
enabled = true
backend = systemd
port = 22
findtime = 10m
maxretry = 5
bantime = 15m
""")
    run("fail2ban-client", "-t")
    run("systemctl", "enable", "fail2ban")
    run("systemctl", "restart", "fail2ban")
    for _ in range(20):
        if run("fail2ban-client", "status", "sshd", capture=True, check=False).returncode == 0:
            return
        time.sleep(0.5)
    raise RuntimeError("Verify the sshd jail with fail2ban-client status sshd.")


def agent(name):
    url, shell = {
        "codex": ("https://chatgpt.com/codex/install.sh", "sh"),
        "claude": ("https://claude.ai/install.sh", "bash"),
    }[name]
    if run("which", name, user="dev", capture=True, check=False).returncode:
        run("bash", "-ec", """
umask 077
script=$(mktemp)
trap 'rm -f "$script"' EXIT
curl --proto '=https' --proto-redir '=https' --retry 3 -fsSL "$1" -o "$script"
"$2" "$script"
""", "install", url, shell, user="dev")
    run(name, "--version", user="dev")


NODE_SETUP = """
umask 077
export NVM_DIR="$HOME/.nvm"
if [ ! -e "$NVM_DIR" ]; then
    git clone -q --depth 1 --branch v0.42.0 https://github.com/nvm-sh/nvm.git "$NVM_DIR"
fi
if ! grep -q 'nvm.sh' "$HOME/.bashrc"; then
    printf '\\n%s\\n%s\\n' 'export NVM_DIR="$HOME/.nvm"' '. "$NVM_DIR/nvm.sh"' >> "$HOME/.bashrc"
fi
. "$NVM_DIR/nvm.sh" --no-use
if ! nvm use default; then
    nvm install --lts
    nvm alias default "$(node -v)"
fi
node --version
npm --version
"""
PM_UNIT = """[Unit]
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
"""


def setup_pm2():
    if (STATE / "pm2").exists():
        run("systemctl", "is-active", "pm2-appsvc")
        return
    config(UNIT_DIR / "pm2-appsvc.service", PM_UNIT)
    run("bash", "-ec", NODE_SETUP + """
npm install --global pm2
mkdir -p ~/.pm2
test -f ~/.pm2/dump.pm2 || echo '[]' > ~/.pm2/dump.pm2
""", user="appsvc")
    run("systemctl", "daemon-reload")
    run("systemctl", "enable", "--now", "pm2-appsvc")
    run("bash", "-ec", """
. "$HOME/.nvm/nvm.sh"
pm2 install pm2-logrotate
pm2 set pm2-logrotate:max_size 10M
pm2 set pm2-logrotate:retain 7
pm2 set pm2-logrotate:compress true
pm2 status
""", user="appsvc")
    (STATE / "pm2").touch()


def setup_postgres():
    if not (STATE / "postgres").exists():
        apt("postgresql")
        run("systemctl", "enable", "--now", "postgresql")
        clusters = output("pg_lsclusters", "--no-header").splitlines()
        require(len(clusters) == 1 and clusters[0].split()[:4] == ["16", "main", "5432", "online"],
                "Expected a single fresh online 16/main cluster on 5432. Check pg_lsclusters.")
        run("psql", "-X", "-c", "ALTER SYSTEM SET listen_addresses = ''", user="postgres")
        run("systemctl", "restart", "postgresql@16-main")
        run("createuser", "--no-superuser", "--no-createdb", "--no-createrole", "appsvc", user="postgres")
        run("createdb", "--owner=appsvc", "myapp", user="postgres")
        run("psql", "-X", "-c", "REVOKE ALL ON DATABASE myapp FROM PUBLIC", user="postgres")
        (STATE / "postgres").touch()
    result = run("psql", "-XAtw", "-d", "myapp", "-c", "SHOW listen_addresses", user="appsvc", capture=True)
    require(not result.stdout.strip(), "Postgres has TCP listeners. Check postgres.md.")


def setup_proxy(name):
    unit = f"{name}.service"
    guard = UNIT_DIR / (unit + ".d") / "server-init.conf"
    require(not os.path.lexists(guard), f"Review incomplete installation and {guard} first")
    if installed(name):
        print(f"Keeping existing {name} configuration and service state.")
        return
    require(not os.path.lexists(UNIT_DIR / unit), f"Existing unit for {name}")
    # Suppress package auto-start without preventing Ubuntu's unit preset step.
    guard.parent.mkdir(exist_ok=True)
    config(guard, "[Unit]\nConditionPathExists=/run/server-init-" + uuid.uuid4().hex + "\n")
    # Keep the guard in place if installation fails part way through.
    run("systemctl", "daemon-reload")
    apt(name, *(["certbot", "python3-certbot-nginx"] if name == "nginx" else []))
    run("systemctl", "disable", unit)
    guard.unlink()
    run("systemctl", "daemon-reload")
    require(run("systemctl", "is-active", "--quiet", unit, check=False).returncode == 3,
            f"Could not confirm {name} is inactive. Check systemctl status {name}.")


def setup_tunnel():
    if not installed("cloudflared"):
        key = Path("/usr/share/keyrings/cloudflare-main.gpg")
        if not key.exists():
            run("curl", "--proto", "=https", "--proto-redir", "=https", "--retry", "3", "-fsSL",
                "https://pkg.cloudflare.com/cloudflare-main.gpg", "-o", STATE / "cloudflare.gpg")
            run("install", "-m", "644", STATE / "cloudflare.gpg", key)
        config("/etc/apt/sources.list.d/cloudflared.list",
               f"deb [signed-by={key}] https://pkg.cloudflare.com/cloudflared any main\n")
        run("apt-get", "update")
        apt("cloudflared")
    run("cloudflared", "--version")


SSH_CONFIG = """PermitRootLogin no
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
AllowUsers deploy dev
AllowAgentForwarding no
AllowTcpForwarding local
X11Forwarding no
"""


def login_key(name, required):
    keys = Path(f"/home/{name}/.ssh/authorized_keys")
    if keys.exists() and keys.stat().st_size:
        print(f"Keeping {name}'s existing keys.")
        return
    while True:
        hint = "" if required else " (Enter to use sudo -iu dev instead)"
        key = input(f"Paste one {name} SSH public key{hint}: ").strip()
        if not key and not required:
            return
        if key.startswith(("ssh-ed25519 ", "ssh-rsa ", "ecdsa-sha2-", "sk-")) and run(
                "ssh-keygen", "-lf", "-", data=key + "\n", user=name, check=False).returncode == 0:
            break
        print("Use a single public .pub key line without options.")
    run("bash", "-ec", """
umask 077
mkdir -p ~/.ssh
chmod 700 ~/.ssh
cat >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
""", data=key + "\n", user=name)


def verify_ssh(client):
    run("sshd", "-t")
    for user in ("deploy", "dev", "root"):
        settings = output("sshd", "-T", "-C", f"user={user},addr={client},host={client}").splitlines()
        for expected in ("authenticationmethods publickey", "pubkeyauthentication yes",
                         "permitrootlogin no", "passwordauthentication no", "kbdinteractiveauthentication no"):
            require(expected in settings, f"SSH conflict for {user}: {expected}")
        allowed = [s.split()[1] for s in settings if s.startswith("allowusers ")]
        require(set(allowed) == {"deploy", "dev"}, "Check conflicting AllowUsers settings.")


def secure_login(target):
    source = ssh_session()
    ensure_user("deploy")
    if output("passwd", "-S", "deploy").split()[1] != "P":
        print("Set a recovery and sudo password for deploy.")
        run("passwd", "deploy")
    login_key("deploy", True)
    login_key("dev", True)
    print("""
Keep this session and recovery console available. In NEW terminals on your computer,
use your actual host and matching identity files to test BOTH commands:
  ssh -S none -o PreferredAuthentications=publickey -t deploy@HOST 'sudo -v && sudo id -un'
  ssh -S none -o PreferredAuthentications=publickey dev@HOST id
Only deploy and dev will retain SSH access. A Pi will allow only this client IP.""")
    if input("Type TESTED after both succeed, or Enter to defer: ") != "TESTED":
        print("SSH and UFW deferred. See init.md step 3.")
        return False
    apt("ufw", "openssh-server")
    require(output("ufw", "status") == "Status: inactive" and
            not any(line.startswith("ufw ") for line in output("ufw", "show", "added").splitlines()),
            "Existing UFW policy detected. Use init.md steps 3–4 manually.")
    require("IPV6=yes" in Path("/etc/default/ufw").read_text().splitlines(),
            "Review IPv6 support before enabling UFW.")
    require(output("systemctl", "is-active", "ssh") == "active", "SSH must be active.")
    rule = ["allow", "22/tcp"] if target == "vps" else ["allow", "from", source, "to", "any", "port", "22", "proto", "tcp"]
    # Arm a timer outside the SSH session before any change to live access.
    unit = "server-init-rollback-" + uuid.uuid4().hex
    rollback = f"""set -u
/usr/sbin/ufw --force disable
/usr/sbin/ufw --force delete {shlex.join(rule)}
/usr/bin/rm -f {SSH_FILE}
/usr/sbin/sshd -t && /usr/bin/systemctl reload ssh
"""
    require(not os.path.lexists(SSH_FILE), "SSH drop-in already exists")
    run("systemd-run", "--unit", unit, "--on-active=5min", "--timer-property=AccuracySec=1s",
        "/bin/bash", "-c", rollback)
    deadline = time.monotonic() + 280
    try:
        config(SSH_FILE, SSH_CONFIG)
        verify_ssh(source)
        run("ufw", "default", "deny", "incoming")
        run("ufw", "default", "allow", "outgoing")
        run("ufw", *rule)
        run("ufw", "--force", "enable")
        run("systemctl", "reload", "ssh")
        run("ufw", "status", "verbose")
        print("Retest both logins now. Without confirmation the changes revert in five minutes.")
        response = input("Type KEEP after both tests succeed, or Enter to roll back: ")
        require(response == "KEEP" and time.monotonic() < deadline, "Confirmation cancelled or expired.")
        run("systemctl", "is-active", "--quiet", unit + ".timer")
        run("systemctl", "stop", unit + ".timer")
    except BaseException:
        print("Reverting SSH and UFW. Check the original session and console.")
        if run("systemctl", "start", unit + ".service", check=False).returncode == 0:
            run("systemctl", "stop", unit + ".timer", check=False)
        raise
    print("SSH and UFW confirmed.")
    return True


def next_steps(target, items, harden):
    print("\nSetup complete. Review your next steps:")
    if not harden:
        print("  Review SSH and firewall hardening:", DOCS + "init.md#3-require-public-keys")
    if items & DEV:
        print("  Open a fresh dev login or run sudo -iu dev, then tmux new -As work")
    if "codex" in items:
        print("  As dev: codex login --device-auth  then  codex")
    if "claude" in items:
        print("  As dev: claude auth login  then  claude")
    if items & {"codex", "claude"}:
        machine = "Raspberry Pi" if target == "pi" else "VPS"
        print(f'  Example prompt: "Set up this {machine} for a Discord bot with PM2 and PostgreSQL.')
        print('  Run server-init --help, then preview the plan without sudo. Give me the admin')
        print('  command to review. Do not apply it."')
        print(f"  Agent preview: server-init --target {target} --install pm2,postgres --dry-run")
    if "pm2" in items:
        print("  As admin: sudo -iu appsvc. Start your app, then pm2 save. Steps 2–3:", DOCS + "services.md")
    if "postgres" in items:
        print("  Local database myapp is ready. Test and back up:", DOCS + "postgres.md")
    if items & WEB:
        print("  Configure the site before enabling the web service:", DOCS + "hosting.md")
    if "cloudflared" in items:
        print("  Set up Access and the connector token:", DOCS + "hosting.md#cloudflare-tunnel")
    print("  Review available OS upgrades: sudo apt update && sudo apt upgrade")


def install(target, items, harden, interactive):
    require(os.geteuid() == 0, "Run from an admin account with sudo. Preview needs no sudo.")
    os.umask(0o022)
    os.environ.update(PATH=ADMIN_PATH, LC_ALL="C", DEBIAN_FRONTEND="noninteractive")
    os.chdir("/")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if shutil.which("cloud-init"):
            run("cloud-init", "status", "--wait")
        preflight(items, harden)
        save_command()
        run("apt-get", "update")
        apt(*BASE.split())
        if items & DEV or harden:
            ensure_user("dev")
        if items & {"pm2", "postgres"}:
            ensure_user("appsvc")
        if harden:
            harden = secure_login(target)
        elif interactive and items & DEV:
            login_key("dev", False)
        if items & {"node", "pm2"}:
            apt("libatomic1")
        for name in OPTIONS:
            if name not in items:
                continue
            print(f"\nInstalling {OPTIONS[name]} …", flush=True)
            if name in ("codex", "claude"):
                agent(name)
            elif name == "node":
                run("bash", "-ec", NODE_SETUP, user="dev")
            elif name in WEB:
                setup_proxy(name)
            else:
                {"updates": configure_updates, "fail2ban": configure_fail2ban,
                 "pm2": setup_pm2, "postgres": setup_postgres, "cloudflared": setup_tunnel}[name]()
            print(f"Verified step: {name}")
    next_steps(target, items, harden)


def main(argv):
    target, items, harden, interactive, apply = parse(argv)
    plan(target, items, harden, interactive)
    if interactive:
        apply = yes("Install this selection now")
    if not apply:
        print("Preview only. Nothing changed.")
        return
    install(target, items, harden, interactive)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nCancelled. Review completed steps before retrying.")
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            print(exc.stderr, file=sys.stderr)
        sys.exit(f"Setup stopped: {exc}\nCompleted steps may remain. Review the output before retrying.")
