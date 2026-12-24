"""Offline installer tests. Never invoke real system administration commands."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import hashlib
import os
import re
import subprocess
import unittest

import setup


class ReleaseTests(TestCase):
    def test_phone_launcher_and_instructions_match(self):
        repo = Path(__file__).resolve().parent
        script = (repo / "docs/go").read_text()
        subprocess.run(["sh", "-n"], input=script, text=True, check=True)
        checksum = hashlib.sha256((repo / "setup.py").read_bytes()).hexdigest()
        self.assertIn("checksum=" + checksum, script)
        revision = re.search(r"^    revision=([a-f0-9]{40})$", script, re.M).group(1)
        for file in ("README.md", "installer.md", "docs/index.html"):
            text = (repo / file).read_text()
            self.assertIn(f"{revision}/setup.py", text)
            if file == "installer.md":
                self.assertIn(checksum, text)
            else:
                self.assertIn("curl -fsSL https://mattbrc.github.io/server-init/go | sh", text)


class MenuTests(TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(setup, "SSH_FILE")).exists.return_value = False
        self.stdout = StringIO()
        out = redirect_stdout(self.stdout)
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)
        env = mock.patch.dict(os.environ, {"SSH_CONNECTION": "192.168.1.7 3333 192.168.1.20 22"})
        env.start()
        self.addCleanup(env.stop)

    def test_agent_preview_is_read_only(self):
        for args in ([], ["--dry-run"]):
            with mock.patch.object(setup, "install") as install, mock.patch.object(setup, "run") as run:
                setup.main(["--target", "pi", "--install", "pm2,postgres"] + args)
                install.assert_not_called()
                run.assert_not_called()
        self.assertIn("Preview only", self.stdout.getvalue())
        self.assertIn("--target pi --install pm2,postgres --apply", self.stdout.getvalue())

    def test_no_prompts_or_access_changes_in_explicit_mode(self):
        with mock.patch.object(setup, "install") as install, mock.patch("builtins.input") as ask:
            setup.main(["--target", "vps", "--install", "claude,codex,claude", "--apply"])
            ask.assert_not_called()
            install.assert_called_once_with("vps", {"codex", "claude"}, False, False)

    def test_help_explains_the_agent_preview_without_a_checkout(self):
        with self.assertRaises(SystemExit) as stop:
            setup.main(["--help"])
        self.assertEqual(stop.exception.code, 0)
        self.assertIn("server-init --target vps --install pm2,postgres --dry-run", self.stdout.getvalue())
        self.assertIn("Leave --apply to the administrator", self.stdout.getvalue())

    def test_handoff_uses_selected_machine(self):
        for target, agent in (("vps", "codex"), ("pi", "claude")):
            with redirect_stdout(StringIO()) as out:
                setup.next_steps(target, {agent}, False)
            self.assertIn(f"server-init --target {target} --install pm2,postgres --dry-run", out.getvalue())

    def test_reject_incomplete_or_conflicting_flags(self):
        for args in ("--apply", "--target pi", "--target pi --install abc",
                     "--target pi --install nginx,caddy", "--target pi --install pm2 --dry-run --apply"):
            with self.subTest(args=args), self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                setup.parse(args.split())

    def test_coding_first_and_cancel(self):
        for answer in ("n", "y"):
            with mock.patch("sys.stdin.isatty", return_value=True), mock.patch.object(setup, "install") as install, \
                    mock.patch("builtins.input", side_effect=["pi", "1", "both", "n", answer]):
                setup.main([])
                if answer == "n":
                    install.assert_not_called()
                else:
                    install.assert_called_once_with("pi", {"codex", "claude"}, False, True)

    def test_custom_menu_without_ssh(self):
        os.environ["SSH_CONNECTION"] = ""
        answers = ["pi", "3"] + ["y" if k == "postgres" else "n" for k in setup.OPTIONS]
        with mock.patch("builtins.input", side_effect=answers):
            self.assertEqual(setup.wizard(), ("pi", {"postgres"}, False))

    def test_nonstandard_port_disables_hardening(self):
        os.environ["SSH_CONNECTION"] = "192.168.1.2 3333 192.168.1.3 2222"
        self.assertIsNone(setup.ssh_session())

    def test_server_preset(self):
        answers = ["vps", "2", "codex", "n", "y", "y", "n", "caddy", "y"]
        with mock.patch("builtins.input", side_effect=answers):
            self.assertEqual(setup.wizard(), ("vps", {"updates", "fail2ban", "codex", "pm2",
                                                       "postgres", "caddy"}, True))

    def test_agent_and_cli_installers_are_unprivileged(self):
        for name in ("codex", "claude"):
            with mock.patch.object(setup, "run") as run:
                run.return_value.returncode = 1
                setup.agent(name)
                self.assertTrue(all(c.kwargs["user"] == "dev" for c in run.call_args_list))
                self.assertEqual(run.call_args.args, (name, "--version"))


class SafetyTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(mock.patch.object(setup, "STATE", self.root))
        self.enterContext(mock.patch.object(setup, "UNIT_DIR", self.root))
        self.enterContext(mock.patch.object(setup, "SSH_FILE", self.root / "test.conf"))
        self.run = self.enterContext(mock.patch.object(setup, "run"))
        self.enterContext(redirect_stdout(StringIO()))

    def test_config_is_repeatable_and_rejects_conflicts(self):
        setup.config(setup.SSH_FILE, "one")
        setup.config(setup.SSH_FILE, "one")
        with self.assertRaises(RuntimeError):
            setup.config(setup.SSH_FILE, "two")
        self.assertEqual(setup.SSH_FILE.read_text(), "one")
        self.assertEqual(setup.SSH_FILE.stat().st_mode & 0o777, 0o644)

    def test_unmanaged_database_is_blocked(self):
        with mock.patch("platform.freedesktop_os_release", return_value={"ID":"ubuntu", "VERSION_ID":"24.04"}), \
                mock.patch("platform.machine", return_value="aarch64"), mock.patch.object(Path, "is_dir", return_value=True), \
                mock.patch.object(setup, "account"), mock.patch.object(setup, "installed", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "PostgreSQL already present"):
                setup.preflight({"postgres"}, False)
            self.run.assert_not_called()

    def test_managed_database_is_only_checked_on_rerun(self):
        (self.root / "postgres").touch()
        self.run.return_value.stdout = "\n"
        setup.setup_postgres()
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.kwargs["user"], "appsvc")
        self.assertIn("SHOW listen_addresses", self.run.call_args.args)

    def test_proxy_stays_guarded_on_install_error(self):
        with mock.patch.object(setup, "installed", return_value=False), \
                mock.patch.object(setup.os.path, "lexists", return_value=False), \
                mock.patch.object(setup, "apt", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                setup.setup_proxy("caddy")
        self.assertTrue((self.root / "caddy.service.d/server-init.conf").exists())

    def test_proxy_disabled_before_guard_removed(self):
        guard = self.root / "nginx.service.d/server-init.conf"
        def check_guard(*args, **kwargs):
            if args[1] == "disable":
                self.assertTrue(guard.exists())
            return mock.Mock(returncode=3)
        self.run.side_effect = check_guard
        with mock.patch.object(setup, "installed", return_value=False), mock.patch.object(setup, "apt") as apt:
            setup.setup_proxy("nginx")
        apt.assert_called_once_with("nginx", "certbot", "python3-certbot-nginx")
        self.run.assert_any_call("systemctl", "disable", "nginx.service")
        self.assertFalse(guard.exists())

    def ssh_mocks(self, answers):
        for name in ("ensure_user", "login_key", "apt", "verify_ssh"):
            self.enterContext(mock.patch.object(setup, name))
        self.enterContext(mock.patch("builtins.input", side_effect=answers))
        self.enterContext(mock.patch.object(setup, "ssh_session", return_value="192.168.1.7"))
        self.enterContext(mock.patch.object(Path, "read_text", return_value="IPV6=yes\n"))
        self.enterContext(mock.patch.object(setup, "output",
                                           side_effect=["deploy P", "Status: inactive", "(None)", "active"]))
        self.run.return_value.returncode = 0

    def test_login_test_must_be_confirmed(self):
        self.ssh_mocks([""])
        self.assertFalse(setup.secure_login("pi"))
        self.run.assert_not_called()
        self.assertFalse(setup.SSH_FILE.exists())

    def test_pi_rollback_armed_before_firewall_then_cancelled(self):
        self.ssh_mocks(["TESTED", "KEEP"])
        self.assertTrue(setup.secure_login("pi"))
        calls = [c.args for c in self.run.call_args_list]
        self.assertEqual(calls[0][0], "systemd-run")
        self.assertIn(("ufw", "allow", "from", "192.168.1.7", "to", "any", "port", "22", "proto", "tcp"), calls)
        self.assertNotIn(("ufw", "allow", "22/tcp"), calls)
        self.assertEqual(calls[-1][0:2], ("systemctl", "stop"))
        self.assertTrue(calls[-1][-1].endswith(".timer"))
        subprocess.run(["bash", "-n"], input=calls[0][-1], text=True, check=True)

    def test_cancel_after_reload_requests_immediate_rollback(self):
        self.ssh_mocks(["TESTED", ""])
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            setup.secure_login("vps")
        calls = [c.args for c in self.run.call_args_list]
        self.assertEqual(calls[-2][:2], ("systemctl", "start"))
        self.assertTrue(calls[-2][-1].endswith(".service"))
        self.assertIn(("ufw", "allow", "22/tcp"), calls)


if __name__ == "__main__":
    unittest.main()
