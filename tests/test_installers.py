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


def create_dummy_driver(directory: Path) -> Path:
    exe = directory / "cua-driver.exe"
    if exe.exists():
        return exe
    cs = 'public class Program { public static void Main() { System.Console.WriteLine("cua-driver 0.0-test"); } }'
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            f"Add-Type -TypeDefinition '{cs}' -OutputAssembly '{exe}' -OutputType ConsoleApplication",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return exe


@unittest.skipUnless(WINDOWS, "PowerShell installer tests are Windows-only")
class PowerShellInstallerTests(unittest.TestCase):
    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as name, tempfile.TemporaryDirectory() as bindir:
            home = Path(name)
            driver = create_dummy_driver(Path(bindir))
            result = run_powershell_installer(
                home,
                "-DryRun",
                "-SkipDriverInstall",
                "-DriverPath",
                str(driver),
                "-Agents",
                "antigravity,claude,codex,cursor,gemini",
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("[dry-run]", result.stdout)
            self.assertEqual([p for p in home.rglob("*") if p.is_file()], [])

    def test_merge_preserves_other_servers_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as name, tempfile.TemporaryDirectory() as bindir:
            home = Path(name)
            driver = create_dummy_driver(Path(bindir))
            claude = home / ".claude.json"
            claude.write_text(
                json.dumps({"mcpServers": {"other": {"command": "other-command", "args": []}}}),
                encoding="utf-8",
            )
            first = run_powershell_installer(
                home,
                "-SkipDriverInstall",
                "-DriverPath",
                str(driver),
                "-Agents",
                "claude,codex,cursor",
            )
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

            second = run_powershell_installer(
                home,
                "-SkipDriverInstall",
                "-DriverPath",
                str(driver),
                "-Agents",
                "claude,codex,cursor",
            )
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn("unchanged:", second.stdout)
            self.assertEqual(list(home.rglob("*.bak-*")), backups_after_first)

    def test_empty_and_whitespace_mcp_config_merges_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as name, tempfile.TemporaryDirectory() as bindir:
            home = Path(name)
            driver = create_dummy_driver(Path(bindir))
            agy_cfg = home / ".gemini" / "config" / "mcp_config.json"
            agy_cfg.parent.mkdir(parents=True, exist_ok=True)
            agy_cfg.write_text("", encoding="utf-8")
            claude_cfg = home / ".claude.json"
            claude_cfg.write_text("   \r\n  ", encoding="utf-8")

            result = run_powershell_installer(
                home,
                "-DriverPath",
                str(driver),
                "-Agents",
                "antigravity,claude",
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            agy_data = json.loads(agy_cfg.read_text(encoding="utf-8"))
            claude_data = json.loads(claude_cfg.read_text(encoding="utf-8"))
            self.assertEqual(agy_data["mcpServers"]["cua-driver"]["args"], ["mcp"])
            self.assertEqual(claude_data["mcpServers"]["cua-driver"]["args"], ["mcp"])
            self.assertGreaterEqual(len(list(home.rglob("*.bak-*"))), 2)

    def test_non_object_json_config_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as name, tempfile.TemporaryDirectory() as bindir:
            home = Path(name)
            driver = create_dummy_driver(Path(bindir))
            agy_cfg = home / ".gemini" / "config" / "mcp_config.json"
            agy_cfg.parent.mkdir(parents=True, exist_ok=True)
            agy_cfg.write_text("[]", encoding="utf-8")

            result = run_powershell_installer(
                home,
                "-DriverPath",
                str(driver),
                "-Agents",
                "antigravity",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to merge non-object JSON", result.stdout + result.stderr)
            self.assertEqual(agy_cfg.read_text(encoding="utf-8"), "[]")

    def test_antigravity_installs_global_skills_and_hybrid_skills(self) -> None:
        with tempfile.TemporaryDirectory() as name, tempfile.TemporaryDirectory() as bindir:
            home = Path(name)
            driver = create_dummy_driver(Path(bindir))
            first = run_powershell_installer(
                home,
                "-DriverPath",
                str(driver),
                "-Agents",
                "antigravity",
                "-HybridSkills",
                "fusion360,excel",
            )
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            for skill in (
                "cua-computer-use",
                "hybrid-chromium-browser",
                "small-model-cascade",
                "hybrid-fusion360",
                "hybrid-excel",
            ):
                self.assertTrue((home / ".gemini" / "config" / "skills" / skill / "SKILL.md").exists(), skill)
                self.assertTrue((home / ".agents" / "skills" / skill / "SKILL.md").exists(), skill)
            backups_after_first = list(home.rglob("*.bak-*"))

            second = run_powershell_installer(
                home,
                "-DriverPath",
                str(driver),
                "-Agents",
                "antigravity",
                "-HybridSkills",
                "fusion360,excel",
            )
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
