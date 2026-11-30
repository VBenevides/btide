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
        self.config = self.home / ".config/btide/config/llm-command"
        self.config.parent.mkdir(parents=True)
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
        self.config.write_text(shlex.quote(str(harness)) + ' "model with spaces"\n')
        result = self.run_command()
        self.assertEqual(result.returncode, 19, result.stderr)
        self.assertEqual((self.home / "calls").read_text(), "model with spaces\n" * 2)
        self.assertIn("LLM command failed with status 19", result.stderr)
        self.assertNotIn("unexpected-download", result.stderr)

    def test_invalid_custom_commands_fail_without_installing_spore(self):
        for command in ("", " \n\t", "missing-harness-xyz", "echo 'unterminated"):
            with self.subTest(command=command):
                self.config.write_text(command)
                result = self.run_command()
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("unexpected-download", result.stderr)

    def test_unreadable_config_type_fails_without_installing_spore(self):
        self.config.mkdir()
        result = self.run_command()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot read LLM command", result.stderr)
        self.assertNotIn("unexpected-download", result.stderr)

    def test_default_keeps_spore_installation_failure_visible(self):
        for content in (None, "spore\n"):
            with self.subTest(content=content):
                if content is not None:
                    self.config.write_text(content)
                result = self.run_command()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("unexpected-download", result.stderr)
                self.assertIn("Spore installer download failed", result.stderr)
