"""Unit tests for universal multi-agent installer install.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from install import install_pyanso


class TestInstaller(unittest.TestCase):
    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            home = Path(td) / "home"
            proj.mkdir()
            home.mkdir()
            res = install_pyanso(agent="all", scope="project", target_dir=proj, home_dir=home, dry_run=True)
            self.assertTrue(res["dry_run"])
            self.assertEqual(set(res["agents"]), {"antigravity", "claude", "cursor", "codex"})
            self.assertFalse((proj / ".agents").exists())
            self.assertFalse((proj / ".claude").exists())
            self.assertFalse((proj / ".cursor").exists())
            self.assertFalse((proj / ".codex").exists())

    def test_antigravity_claude_cursor_codex_isolated_installs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            home = Path(td) / "home"
            proj.mkdir()
            home.mkdir()
            # Pre-populate unrelated MCP server in .mcp.json to test non-destructive merge
            (proj / ".mcp.json").write_text(json.dumps({
                "mcpServers": {"other-tool": {"command": "echo", "args": ["ok"]}}
            }), encoding="utf-8")

            install_pyanso(agent="antigravity", scope="project", target_dir=proj, home_dir=home)
            self.assertTrue((proj / ".agents" / "plugins" / "pyan-so" / "plugin.json").is_file())
            self.assertTrue((proj / ".agents" / "plugins" / "pyan-so" / "hooks.json").is_file())

            install_pyanso(agent="claude", scope="project", target_dir=proj, home_dir=home)
            self.assertTrue((proj / ".claude" / "skills" / "pyan-so-publish" / "SKILL.md").is_file())
            mcp_data = json.loads((proj / ".mcp.json").read_text(encoding="utf-8"))
            self.assertIn("other-tool", mcp_data["mcpServers"])
            self.assertIn("pyan-so", mcp_data["mcpServers"])

            install_pyanso(agent="cursor", scope="project", target_dir=proj, home_dir=home)
            self.assertTrue((proj / ".cursor" / "skills" / "pyan-so-translate" / "SKILL.md").is_file())
            self.assertIn("pyan-so", json.loads((proj / ".cursor" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"])

            install_pyanso(agent="codex", scope="project", target_dir=proj, home_dir=home)
            self.assertTrue((proj / ".codex" / "skills" / "pyan-so-calibrate" / "SKILL.md").is_file())
            self.assertTrue((proj / ".codex" / "pyan-so-runtime" / "cli.py").is_file())


if __name__ == "__main__":
    unittest.main()
