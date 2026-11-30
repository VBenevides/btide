"""Real tmux attachment, shell lifetime and missing-terminal regressions."""

import os
import pty
import select
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(
    shutil.which("tmux") and shutil.which("bash"), "tmux and Bash required"
)
class BtideLauncherTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.project = self.root / "project with 'quotes' ; $(touch INJECTED)"
        self.project.mkdir()
        self.socket = "btide-launcher-test-" + uuid.uuid4().hex
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.real_tmux = shutil.which("tmux")
        wrapper = self.bin / "tmux"
        wrapper.write_text(
            "#!/bin/sh\nexec "
            + shlex.quote(self.real_tmux)
            + " -L "
            + self.socket
            + ' "$@"\n'
        )
        wrapper.chmod(0o755)
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
            TERM="xterm-256color",
            BTIDE_TMUX_SOCKET=self.socket,
        )
        for key in (
            "TMUX",
            "TMUX_PANE",
            "KITTY_WINDOW_ID",
            "DISPLAY",
            "WAYLAND_DISPLAY",
        ):
            self.env.pop(key, None)
        self.addCleanup(
            lambda: subprocess.run(
                [self.real_tmux, "-L", self.socket, "kill-server"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        )

    def tmux(self, *args):
        return subprocess.check_output(
            [self.real_tmux, "-L", self.socket, *args],
            env=self.env,
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        )

    def start_shell(self, shell, env, executable=False):
        script = self.root / "launch.sh"
        prefix = (
            "source " + shlex.quote(str(ROOT / "config/btide.sh")) + "\n"
            '_tm_editor_cmd() { printf "sleep 120\\n"; }\n'
            '_TM_PI_CMD="sleep 120"\n'
            '_TM_GIT_CMD="sleep 120"\n_TM_SHELL_CMD="sleep 120"\n_TM_RANGER_CMD="sleep 120"\n'
        )
        if executable:
            prefix = ""
            (self.bin / "btide").symlink_to(ROOT / "config/btide.sh")
            editor = self.bin / "nvim"
            editor.write_text("#!/bin/sh\nexec sleep 120\n")
            editor.chmod(0o755)
        script.write_text(
            prefix
            + 'before=$$\nbtide\nbtide_status=$?\nprintf "SHELL_RETURNED:%s:%s:%s\\n" "$before" "$$" "$btide_status"\n'
        )
        master, slave = pty.openpty()
        process = subprocess.Popen(
            [shell, str(script)],
            cwd=self.project,
            env=env,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
        )
        os.close(slave)
        self.addCleanup(os.close, master)
        self.addCleanup(lambda: self.stop_shell(process))
        return process, master

    @staticmethod
    def stop_shell(process):
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)

    def wait_client(self, process):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.fail("Launching shell exited before tmux attached")
            try:
                clients = self.tmux("list-clients", "-F", "#{client_pid}")
                if clients.strip():
                    return clients.strip()
            except subprocess.CalledProcessError:
                pass
            time.sleep(0.05)
        self.fail("Timed out waiting for tmux attachment")

    def read_output(self, master):
        data = bytearray()
        while select.select([master], [], [], 0.1)[0]:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                break
            if not chunk:
                break
            data.extend(chunk)
        return data.decode(errors="replace")

    def test_kill_server_stops_all_btide_sessions_and_next_launch_loads_config(self):
        assert self.real_tmux is not None
        config = self.home / ".config/btide/tmux.conf"
        config.parent.mkdir(parents=True)
        config.write_text("set -g @config_version old\n")
        self.tmux("-f", str(config), "new-session", "-d", "-s", "first", "sleep 120")
        self.tmux("new-session", "-d", "-s", "second", "sleep 120")
        self.assertEqual(len(self.tmux("list-sessions").splitlines()), 2)
        other_socket = self.socket + "-other"
        self.addCleanup(
            lambda real_tmux=self.real_tmux: subprocess.run(
                [real_tmux, "-L", other_socket, "kill-server"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        )
        subprocess.run(
            [
                self.real_tmux,
                "-L",
                other_socket,
                "-f",
                "/dev/null",
                "new-session",
                "-d",
                "-s",
                "unrelated",
                "sleep 120",
            ],
            env=self.env,
            check=True,
            capture_output=True,
            timeout=5,
        )
        other_tmux = subprocess.check_output(
            [
                self.real_tmux,
                "-L",
                other_socket,
                "display-message",
                "-p",
                "#{socket_path},#{pid},0",
            ],
            env=self.env,
            text=True,
            timeout=5,
        ).strip()
        config.write_text("set -g @config_version new\n")
        result = subprocess.run(
            [str(ROOT / "config/btide.sh"), "kill-server"],
            env=dict(self.env, TMUX=other_tmux),
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        stopped = subprocess.run(
            [self.real_tmux, "-L", self.socket, "list-sessions"],
            env=self.env,
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertNotEqual(stopped.returncode, 0, stopped.stdout)
        unrelated = subprocess.check_output(
            [
                self.real_tmux,
                "-L",
                other_socket,
                "list-sessions",
                "-F",
                "#{session_name}",
            ],
            env=self.env,
            text=True,
            timeout=5,
        )
        self.assertEqual(unrelated.strip(), "unrelated")
        process, _master = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        self.assertEqual(
            self.tmux("show-options", "-gqv", "@config_version").strip(), "new"
        )
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_kill_server_reports_failure_when_server_is_not_running(self):
        result = subprocess.run(
            [str(ROOT / "config/btide.sh"), "kill-server"],
            env=self.env,
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.strip())

    def test_attach_in_existing_kitty_or_headless_terminal_returns_to_original_shell(
        self,
    ):
        for terminal in ("kitty", "headless", "graphical"):
            for shell in filter(None, (shutil.which("bash"), shutil.which("zsh"))):
                with self.subTest(terminal=terminal, shell=shell):
                    env = dict(self.env)
                    if terminal == "kitty":
                        env.update(KITTY_WINDOW_ID="1", DISPLAY=":test-no-new-window")
                    elif terminal == "graphical":
                        env.update(DISPLAY=":test-no-new-window")
                    process, master = self.start_shell(shell, env)
                    self.wait_client(process)
                    name = self.tmux("list-sessions", "-F", "#{session_name}").strip()
                    panes = self.tmux(
                        "list-panes", "-s", "-t", name, "-F", "#{pane_current_path}"
                    )
                    self.assertTrue(
                        all(path == str(self.project) for path in panes.splitlines())
                    )
                    self.tmux("detach-client", "-s", name)
                    self.assertEqual(process.wait(timeout=5), 0)
                    output = self.read_output(master)
                    self.assertIn(
                        f"SHELL_RETURNED:{process.pid}:{process.pid}:0", output
                    )
                    settings = (self.home / ".config/btide/config.yml").read_text()
                    for line in (
                        "open_separate_window: false",
                        "llm_command: spore",
                        "tmux_config: true",
                        "nvim_config: true",
                    ):
                        self.assertIn(line, settings)
                    self.assertFalse((self.project / "INJECTED").exists())
                    self.tmux("kill-server")

    def test_terminal_title_shows_project_folder_across_tabs(self):
        config = self.home / ".config/btide/tmux.conf"
        config.parent.mkdir(parents=True)
        config.write_text((ROOT / "config/tmux/tmux.conf").read_text())
        process, master = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        self.assertEqual(self.tmux("show-options", "-gv", "set-titles").strip(), "on")
        title_format = self.tmux("show-options", "-gv", "set-titles-string").strip()
        expected = "BTIDE - " + self.project.name
        self.assertEqual(
            self.tmux("display-message", "-p", title_format).strip(), expected
        )
        self.assertIn("\x1b]0;" + expected + "\x07", self.read_output(master))
        self.tmux("select-window", "-t", ":Shell")
        self.assertEqual(
            self.tmux("display-message", "-p", title_format).strip(), expected
        )
        self.assertFalse((self.project / "INJECTED").exists())
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_alt_navigation_reaches_spore_and_still_selects_other_panes(self):
        config = self.home / ".config/btide/tmux.conf"
        config.parent.mkdir(parents=True)
        config.write_text((ROOT / "config/tmux/tmux.conf").read_text())
        recorder = self.root / "record_keys.py"
        ready = self.root / "ready"
        received = self.root / "received"
        recorder.write_text(
            "import os, tty\n"
            "from pathlib import Path\n"
            "tty.setraw(0)\n"
            f"Path({str(ready)!r}).touch()\n"
            f'with open({str(received)!r}, "wb", buffering=0) as output:\n'
            "    while True:\n"
            "        output.write(os.read(0, 1024))\n"
        )
        process, master = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        self.tmux("select-window", "-t", ":LLM")
        self.tmux(
            "respawn-pane",
            "-k",
            "-t",
            ":LLM",
            shlex.join([sys.executable, str(recorder)]),
        )
        deadline = time.monotonic() + 5
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(ready.exists(), "Key recorder did not start")
        expected = b""
        for sequence in (b"\x1b[1;3D", b"\x1b[1;3C", b"\x1bh", b"\x1bl"):
            with self.subTest(sequence=sequence):
                expected += sequence
                os.write(master, sequence)
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    if received.exists() and received.read_bytes() == expected:
                        break
                    time.sleep(0.02)
                self.assertEqual(received.read_bytes(), expected)
        self.tmux("select-window", "-t", ":Code")
        left = self.tmux("display-message", "-p", "#{pane_id}").strip()
        right = self.tmux(
            "split-window", "-h", "-P", "-F", "#{pane_id}", "sleep 120"
        ).strip()
        for sequence, target in (
            (b"\x1b[1;3D", left),
            (b"\x1b[1;3C", right),
            (b"\x1bh", left),
            (b"\x1bl", right),
        ):
            with self.subTest(sequence=sequence, target=target):
                os.write(master, sequence)
                active = ""
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    active = self.tmux("display-message", "-p", "#{pane_id}").strip()
                    if active == target:
                        break
                    time.sleep(0.02)
                self.assertEqual(active, target)
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_llm_modified_keys_retain_modifiers_without_pane_negotiation(self):
        config = self.home / ".config/btide/tmux.conf"
        config.parent.mkdir(parents=True)
        config.write_text((ROOT / "config/tmux/tmux.conf").read_text())
        recorder = self.root / "record_keys.py"
        ready = self.root / "ready"
        received = self.root / "received"
        recorder.write_text(
            "import os, tty\n"
            "from pathlib import Path\n"
            "tty.setraw(0)\n"
            f"Path({str(ready)!r}).touch()\n"
            f'with open({str(received)!r}, "wb", buffering=0) as output:\n'
            "    while True:\n"
            "        output.write(os.read(0, 1024))\n"
        )
        process, master = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        # Exercise the same physical keys in LLM and an ordinary shell window.
        for window in ("LLM", "Shell"):
            self.tmux("select-window", "-t", ":" + window)
            ready.unlink(missing_ok=True)
            self.tmux(
                "respawn-pane", "-k", "-t", ":" + window,
                shlex.join([sys.executable, str(recorder)]),
            )
            deadline = time.monotonic() + 5
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(ready.exists(), "Key recorder did not start")
            expected = b""
            for sequence, llm_bytes, shell_bytes in (
                (b"\x0a", b"\x1b[106;5u", b"\x0a"),
                (b"\x1b[106;5u", b"\x1b[106;5u", b"\x0a"),
                (b"\x08", b"\x1b[127;5u", b"\x08"),
                (b"\x1b[127;5u", b"\x1b[127;5u", b"\x08"),
                (b"\x1b[27;2;13~", b"\x1b[13;2u", b"\x0d"),
                (b"\x1b[13;2u", b"\x1b[13;2u", b"\x0d"),
                (b"\x0d", b"\x0d", b"\x0d"),
                (b"\x7f", b"\x7f", b"\x7f"),
            ):
                with self.subTest(window=window, sequence=sequence):
                    expected += llm_bytes if window == "LLM" else shell_bytes
                    os.write(master, sequence)
                    deadline = time.monotonic() + 2
                    while time.monotonic() < deadline:
                        if received.exists() and received.read_bytes() == expected:
                            break
                        time.sleep(0.02)
                    self.assertEqual(received.read_bytes(), expected)
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_btide_config_is_loaded_then_tmux_config_false_falls_back(self):
        config = self.home / ".config/btide/tmux.conf"
        config.parent.mkdir(parents=True)
        settings = config.parent / "config.yml"
        content = (ROOT / "config/tmux/tmux.conf").read_text()
        fish = shutil.which("fish")
        if fish:
            content += "\nset -g default-shell " + shlex.quote(fish) + "\n"
        config.write_text(content + "\nset -g @config_source btide\n")
        default = self.home / ".tmux.conf"
        default.write_text("set -g @config_source personal\n")
        for expected in ("btide", "personal"):
            with self.subTest(expected=expected):
                process, _master = self.start_shell(shutil.which("bash"), self.env)
                self.wait_client(process)
                self.assertEqual(
                    self.tmux("show-options", "-gqv", "@config_source").strip(),
                    expected,
                )
                self.assertEqual(len(self.tmux("list-windows").splitlines()), 5)
                self.assertEqual(
                    self.tmux("show-options", "-gqv", "allow-passthrough").strip(),
                    "on" if expected == "btide" else "off",
                )
                self.tmux("detach-client")
                self.assertEqual(process.wait(timeout=5), 0)
                self.tmux("kill-server")
                if expected == "btide":
                    settings.write_text("tmux_config: false\n")
        self.assertEqual(default.read_text(), "set -g @config_source personal\n")

    def test_executable_launches_without_sourcing_and_returns_to_original_shell(self):
        process, master = self.start_shell(
            shutil.which("bash"), self.env, executable=True
        )
        self.wait_client(process)
        name = self.tmux("list-sessions", "-F", "#{session_name}").strip()
        self.assertEqual(
            self.tmux("list-windows", "-t", name, "-F", "#{window_name}").splitlines(),
            ["Code", "LLM", "Git", "Shell", "Ranger"],
        )
        self.assertEqual(
            len(self.tmux("list-panes", "-t", name + ":Code").splitlines()), 1
        )
        commands = self.tmux(
            "list-panes", "-s", "-t", name, "-F", "#{pane_start_command}"
        )
        self.assertEqual(commands.count("tmux wait-for"), 4)
        self.tmux("detach-client", "-s", name)
        self.assertEqual(process.wait(timeout=5), 0)
        self.assertIn(
            f"SHELL_RETURNED:{process.pid}:{process.pid}:0", self.read_output(master)
        )

    def test_launch_prunes_old_backups_in_the_background(self):
        config = self.home / ".config/btide"
        config.mkdir(parents=True)
        shutil.copy2(ROOT / "scripts/maintenance.py", config / "maintenance.py")
        state = self.home / ".local/share/btide"
        (state / "smart-approve").mkdir(parents=True)
        (state / "nvim.conf").mkdir()
        old = self.home / ".local/bin/btide.1600000000000000000.bak"
        old.parent.mkdir(parents=True)
        old.write_text("old")
        process, _ = self.start_shell(shutil.which("bash"), self.env, executable=True)
        self.wait_client(process)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and (
            old.exists() or (state / "smart-approve").exists()
        ):
            time.sleep(0.1)
        self.assertFalse(old.exists())
        self.assertFalse((state / "smart-approve").exists())
        self.assertTrue((state / "nvim.conf").exists())
        self.assertEqual((self.home / ".cache/btide/prune.log").read_text(), "")

    def test_launch_without_maintenance_script_still_starts(self):
        process, _ = self.start_shell(shutil.which("bash"), self.env, executable=True)
        self.wait_client(process)
        self.assertFalse((self.home / ".cache/btide/prune.log").exists())

    def test_tabs_start_only_when_selected(self):
        script = self.root / "tabs.sh"
        script.write_text(
            "source " + shlex.quote(str(ROOT / "config/btide.sh")) + "\n"
            '_TM_EDITOR_CMD="sleep 120"\n'
            '_TM_PI_CMD="echo started >> pi.started; sleep 120"\n'
            '_TM_GIT_CMD="echo started >> git.started; sleep 120"\n'
            '_TM_SHELL_CMD="echo started >> shell.started; sleep 120"\n'
            '_TM_RANGER_CMD="echo started >> ranger.started; sleep 120"\n'
            'tmux new-session -d -s tabs -n Code -c "$PWD" "$_TM_EDITOR_CMD"\n'
            "tmux set-option -t tabs renumber-windows off\n"
            "_tm_install_keybindings\n_tm_install_lazy_hook tabs\n"
            '_tm_create_pi_window tabs "$PWD"\n'
            '_tm_create_git_window tabs "$PWD"\n'
            '_tm_create_shell_window tabs "$PWD"\n'
            '_tm_create_ranger_window tabs "$PWD"\n'
        )
        subprocess.run(
            ["bash", str(script)], cwd=self.project, env=self.env, check=True
        )
        self.assertEqual(
            self.tmux(
                "list-windows", "-t", "tabs", "-F", "#{window_name}"
            ).splitlines(),
            ["Code", "LLM", "Git", "Shell", "Ranger"],
        )
        self.assertEqual(
            len(self.tmux("list-panes", "-t", "tabs:Code").splitlines()), 1
        )
        self.assertFalse(list(self.project.glob("*.started")))
        for tab, marker in [
            ("LLM", "pi"),
            ("Git", "git"),
            ("Shell", "shell"),
            ("Ranger", "ranger"),
        ]:
            self.tmux("select-window", "-t", "tabs:" + tab)
            path = self.project / (marker + ".started")
            deadline = time.monotonic() + 5
            while not path.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(path.exists(), tab)
            self.tmux("select-window", "-t", "tabs:Code")
            self.tmux("select-window", "-t", "tabs:" + tab)
            self.assertEqual(path.read_text(), "started\n")

    def test_llm_command_default_is_created_and_custom_value_is_preserved(self):
        process, _ = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        config = self.home / ".config/btide/config.yml"
        self.assertIn("llm_command: spore\n", config.read_text())
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)
        config.write_text(
            config.read_text().replace(
                "llm_command: spore\n", "llm_command: other-harness --model example\n"
            )
        )
        process, _ = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        self.assertIn(
            "llm_command: other-harness --model example\n", config.read_text()
        )

    def test_repair_renames_existing_pig_tab_without_restarting_it(self):
        process, _ = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        pane = self.tmux("display-message", "-p", "-t", ":LLM", "#{pane_id}").strip()
        self.tmux("rename-window", "-t", ":LLM", "PiG")
        self.tmux("detach-client")
        self.assertEqual(process.wait(timeout=5), 0)
        process, _ = self.start_shell(shutil.which("bash"), self.env)
        self.wait_client(process)
        self.assertEqual(
            self.tmux("display-message", "-p", "-t", ":LLM", "#{pane_id}").strip(),
            pane,
        )
        self.assertEqual(len(self.tmux("list-windows").splitlines()), 5)

    def test_missing_kitty_fails_before_creating_session(self):
        config = self.home / ".config/btide/config.yml"
        config.parent.mkdir(parents=True)
        config.write_text("open_separate_window: true\n")
        (config.parent / "kitty.conf").write_text("# Kitty enabled\n")
        env = dict(self.env, DISPLAY=":test", PATH=str(self.bin))
        process, master = self.start_shell(shutil.which("bash"), env)
        self.assertEqual(process.wait(timeout=5), 0)
        output = self.read_output(master)
        self.assertIn("Kitty is missing", output)
        self.assertIn(f"SHELL_RETURNED:{process.pid}:{process.pid}:1", output)
        result = subprocess.run(
            [self.real_tmux, "-L", self.socket, "list-sessions"],
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_invalid_configuration_does_not_create_session(self):
        config = self.home / ".config/btide/config.yml"
        config.parent.mkdir(parents=True)
        for content in (
            "open_separate_window: yes\n",
            "open_separate_window: false\nopen_separate_window: true\n",
            "unknown_setting: true\n",
            "llm_command:\n",
            "not a setting\n",
        ):
            for shell in filter(None, (shutil.which("bash"), shutil.which("zsh"))):
                with self.subTest(content=content, shell=shell):
                    config.write_text(content)
                    process, _master = self.start_shell(shell, self.env)
                    self.assertEqual(process.wait(timeout=5), 0)
                    self.assertEqual(config.read_text(), content)
                    result = subprocess.run(
                        [self.real_tmux, "-L", self.socket, "list-sessions"],
                        capture_output=True,
                        timeout=5,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0)

    def test_unreadable_configuration_does_not_create_session(self):
        config = self.home / ".config/btide/config.yml"
        config.mkdir(parents=True)
        process, master = self.start_shell(shutil.which("bash"), self.env)
        self.assertEqual(process.wait(timeout=5), 0)
        self.assertIn("Cannot read BTIDE settings", self.read_output(master))
        self.assertTrue(config.is_dir())
        result = subprocess.run(
            [self.real_tmux, "-L", self.socket, "list-sessions"],
            capture_output=True,
            timeout=5,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
