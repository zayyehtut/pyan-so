"""Subprocess JSON-RPC 2.0 tests for mcp/server.py (100% stdlib stdio MCP)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestMcpServer(unittest.TestCase):
    def _send(self, proc: subprocess.Popen[str], obj: dict) -> dict | None:
        assert proc.stdin and proc.stdout
        proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        if "id" not in obj:
            return None
        line = proc.stdout.readline()
        self.assertTrue(line, "Expected JSON-RPC response line from MCP server")
        return json.loads(line)

    def test_handshake_tools_list_and_new_tools(self) -> None:
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "mcp" / "server.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            init = self._send(proc, {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}},
            })
            self.assertEqual(init["result"]["serverInfo"]["name"], "pyan-so")
            self.assertEqual(init["result"]["serverInfo"]["version"], "1.1.0")
            self._send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

            tlist = self._send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t["name"] for t in tlist["result"]["tools"]]
            self.assertEqual(len(names), 15)
            for expected in (
                "pyanso_doctor", "pyanso_inspect", "pyanso_init_book", "pyanso_plan_work",
                "pyanso_update_unit", "pyanso_lock_unit", "pyanso_lock_voice_bible",
                "pyanso_extract_cover", "pyanso_render_cover",
                "pyanso_extract_session", "pyanso_extract_segments", "pyanso_check_burmese",
                "pyanso_glossary_impact", "pyanso_splice_epub", "pyanso_bind_release",
            ):
                self.assertIn(expected, names)

            doc = self._send(proc, {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "pyanso_doctor", "arguments": {}},
            })
            self.assertFalse(doc["result"]["isError"])
            payload = json.loads(doc["result"]["content"][0]["text"])
            self.assertTrue(payload["ready_for_mode_a"])
            self.assertTrue(payload["ready_for_mode_b"])

            with tempfile.TemporaryDirectory() as td:
                bdir = Path(td) / "mcp-book"
                self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "pyanso_init_book", "arguments": {"book_dir": str(bdir), "title_en": "MCP Test"}},
                })
                lvb = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "pyanso_lock_voice_bible", "arguments": {"book_dir": str(bdir), "locked": True}},
                })
                self.assertTrue(json.loads(lvb["result"]["content"][0]["text"])["voice_bible_locked"])

                out_md = bdir / "translated" / "s01_my.md"
                out_md.write_text("မင်္ဂလာပါ။\n", encoding="utf-8")
                uu = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "pyanso_update_unit",
                        "arguments": {"book_dir": str(bdir), "unit_id": "s01", "status": "polished", "output_file": "translated/s01_my.md"},
                    },
                })
                uu_data = json.loads(uu["result"]["content"][0]["text"])
                self.assertEqual(uu_data["status"], "polished")
                self.assertTrue(uu_data["content_sha256"])

                lu = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {"name": "pyanso_lock_unit", "arguments": {"book_dir": str(bdir), "unit_id": "s01", "locked": True}},
                })
                self.assertTrue(json.loads(lu["result"]["content"][0]["text"])["human_locked"])
        finally:
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None:
                    pipe.close()
            proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
