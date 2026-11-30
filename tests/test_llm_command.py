"""LLM harness configuration without network access."""

import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("bash"), "Bash required")
class LlmCommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.settings = self.home / ".config/btide/config.yml"
        self.legacy = self.home / ".config/btide/config/llm-command"
        self.settings.parent.mkdir(parents=True)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        curl = self.bin / "curl"
        curl.write_text("#!/bin/sh\necho unexpected-download >&2\nexit 23\n")
        curl.chmod(0o755)
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
        )

    def run_command(self):
        return subprocess.run(
            [
                "bash",
                "-c",
                "source " + shlex.quote(str(ROOT / "config/btide.sh"))
                + '\nexec /bin/sh -c "$_TM_PI_CMD"',
            ],
            env=self.env,
            cwd=self.home,
            capture_output=True,
            text=True,
            timeout=5,
        )

    def test_custom_command_supports_arguments_quotes_and_restart(self):
        harness = self.bin / "other harness"
        harness.write_text(
            "#!/bin/sh\n"
            'printf "%s\\n" "$1" >> "$HOME/calls"\n'
            'if [ -e "$HOME/started" ]; then exit 19; fi\n'
            'touch "$HOME/started"\n'
        )
        harness.chmod(0o755)
        self.settings.write_text(
            "llm_command: " + shlex.quote(str(harness)) + ' "model with spaces"\n'
        )
        result = self.run_command()
        self.assertEqual(result.returncode, 19, result.stderr)
        self.assertEqual((self.home / "calls").read_text(), "model with spaces\n" * 2)
        self.assertIn("LLM command failed with status 19", result.stderr)
        self.assertNotIn("unexpected-download", result.stderr)

    def test_legacy_command_file_is_still_honored(self):
        harness = self.bin / "legacy harness"
        harness.write_text(
            "#!/bin/sh\n" 'printf "%s\\n" "$1" >> "$HOME/calls"\n' "exit 7\n"
        )
        harness.chmod(0o755)
        self.legacy.parent.mkdir(parents=True)
        self.legacy.write_text(shlex.quote(str(harness)) + " from-legacy\n")
        self.settings.write_text("open_separate_window: false\n")
        result = self.run_command()
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertEqual((self.home / "calls").read_text(), "from-legacy\n")

    def test_settings_file_wins_over_the_legacy_file(self):
        harness = self.bin / "harness"
        harness.write_text(
            "#!/bin/sh\n" 'printf "%s\\n" "$1" >> "$HOME/calls"\n' "exit 3\n"
        )
        harness.chmod(0o755)
        self.legacy.parent.mkdir(parents=True)
        self.legacy.write_text(shlex.quote(str(harness)) + " from-legacy\n")
        self.settings.write_text(
            "llm_command: " + shlex.quote(str(harness)) + " from-settings\n"
        )
        result = self.run_command()
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual((self.home / "calls").read_text(), "from-settings\n")

    def test_invalid_custom_commands_fail_without_installing_spore(self):
        for command in ("missing-harness-xyz", "echo 'unterminated"):
            with self.subTest(command=command):
                self.settings.write_text("llm_command: " + command + "\n")
                result = self.run_command()
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("unexpected-download", result.stderr)

    def test_unreadable_legacy_command_fails_without_installing_spore(self):
        self.settings.write_text("open_separate_window: false\n")
        self.legacy.mkdir(parents=True)
        result = self.run_command()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot read LLM command", result.stderr)
        self.assertNotIn("unexpected-download", result.stderr)

    def test_default_keeps_spore_installation_failure_visible(self):
        for content in (None, "llm_command: spore\n", "llm_command: spore   \n"):
            with self.subTest(content=content):
                if content is not None:
                    self.settings.write_text(content)
                result = self.run_command()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("unexpected-download", result.stderr)
                self.assertIn("Spore installer download failed", result.stderr)
