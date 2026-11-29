#!/usr/bin/env python3
"""Installer and harness static tests.

These tests use a temporary USERPROFILE/HOME. They never write to the real
agent configuration of the machine running them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"


def powershell_script_env(home: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)
    return env


def run_powershell_installer(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    command = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(ROOT / "install.ps1"),
        *args,
    ]
    return subprocess.run(
        command,
        check=False,
        env=powershell_script_env(home),
        text=True,
        capture_output=True,
        timeout=60,
    )


@unittest.skipUnless(WINDOWS, "PowerShell installer tests are Windows-only")
class PowerShellInstallerTests(unittest.TestCase):
    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            result = run_powershell_installer(
                home,
                "-DryRun",
                "-SkipDriverInstall",
                "-Agents",
                "antigravity,claude,codex,cursor,gemini",
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("[dry-run]", result.stdout)
            self.assertEqual([p for p in home.rglob("*") if p.is_file()], [])

    def test_merge_preserves_other_servers_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            claude = home / ".claude.json"
            claude.write_text(
                json.dumps({"mcpServers": {"other": {"command": "other-command", "args": []}}}),
                encoding="utf-8",
            )
            first = run_powershell_installer(home, "-SkipDriverInstall", "-Agents", "claude,codex,cursor")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            data = json.loads(claude.read_text(encoding="utf-8"))
            self.assertIn("other", data["mcpServers"])
            entry = data["mcpServers"]["cua-driver"]
            self.assertEqual(entry["args"], ["mcp"])
            self.assertTrue(Path(entry["command"].replace("/", "\\")).suffix.lower() == ".exe")
            self.assertTrue(
                (home / ".codex" / "config.toml").read_text(encoding="utf-8").count("[mcp_servers.cua-driver]") == 1
            )
            self.assertTrue((home / ".claude" / "skills" / "cua-computer-use" / "SKILL.md").exists())
            self.assertTrue((home / ".cursor" / "rules" / "cua-computer-use.mdc").exists())
            backups_after_first = list(home.rglob("*.bak-*"))

            second = run_powershell_installer(home, "-SkipDriverInstall", "-Agents", "claude,codex,cursor")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn("unchanged:", second.stdout)
            self.assertEqual(list(home.rglob("*.bak-*")), backups_after_first)


class HarnessStaticTests(unittest.TestCase):
    def test_task_inventory_is_unique_and_large_enough(self) -> None:
        sys.path.insert(0, str(ROOT / "evals"))
        try:
            import run as eval_run
        finally:
            sys.path.pop(0)
        ids = [task[0] for task in eval_run.TASKS]
        self.assertGreaterEqual(len(ids), 15)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("browser-form-submit", ids)
        self.assertIn("verify-state-document-value", ids)

    def test_shell_installer_is_executable_shape(self) -> None:
        text = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env bash"))
        self.assertIn("--dry-run", text)
        self.assertIn("mcpServers", text)
        self.assertIn("cua-driver", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
