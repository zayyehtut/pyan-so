"""Subprocess JSON-RPC 2.0 tests for mcp/server.py (v1.2.0 6-tool coarse-grained MCP)."""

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

    def test_handshake_six_tools_and_dispatch(self) -> None:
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
            self.assertEqual(init["result"]["serverInfo"]["version"], "1.2.0")
            self._send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

            tlist = self._send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t["name"] for t in tlist["result"]["tools"]]
            self.assertEqual(len(names), 6)
            for expected in (
                "pyanso_doctor",
                "pyanso_inspect",
                "pyanso_state",
                "pyanso_extract",
                "pyanso_check_burmese",
                "pyanso_publish",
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
                init_res = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "init", "book_dir": str(bdir), "title_en": "MCP Test"}},
                })
                self.assertFalse(init_res["result"]["isError"])
                self.assertTrue((bdir / "glossary.json").is_file())

                lvb = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "lock_voice_bible", "book_dir": str(bdir), "locked": True}},
                })
                self.assertTrue(json.loads(lvb["result"]["content"][0]["text"])["voice_bible_locked"])

                out_md = bdir / "translated" / "s01_my.md"
                out_md.write_text("မင်္ဂလာပါ။\n", encoding="utf-8")
                uu = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "pyanso_state",
                        "arguments": {"action": "update_unit", "book_dir": str(bdir), "unit_id": "s01", "status": "polished", "output_file": "translated/s01_my.md"},
                    },
                })
                uu_data = json.loads(uu["result"]["content"][0]["text"])
                self.assertEqual(uu_data["status"], "polished")
                self.assertTrue(uu_data["content_sha256"])

                lu = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "lock_unit", "book_dir": str(bdir), "unit_id": "s01", "locked": True}},
                })
                self.assertTrue(json.loads(lu["result"]["content"][0]["text"])["human_locked"])

                pl = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "plan", "book_dir": str(bdir)}},
                })
                self.assertEqual(json.loads(pl["result"]["content"][0]["text"])["locked_count"], 1)

                snap = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "glossary_impact", "book_dir": str(bdir), "snapshot": True}},
                })
                self.assertEqual(json.loads(snap["result"]["content"][0]["text"])["entry_count"], 1)

                bun = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "bundle", "book_dir": str(bdir)}},
                })
                bun_path = json.loads(bun["result"]["content"][0]["text"])["bundle_path"]
                self.assertTrue(Path(bun_path).is_file())

                dest = Path(td) / "restored"
                unb = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 11,
                    "method": "tools/call",
                    "params": {"name": "pyanso_state", "arguments": {"action": "unbundle", "zip_path": bun_path, "dest_dir": str(dest)}},
                })
                unb_data = json.loads(unb["result"]["content"][0]["text"])
                self.assertTrue(unb_data["has_state"])

                src_md = bdir / "src.md"
                src_md.write_text("# Ch 1\n\nWe met Daniel Kahneman in Zurich.\n\n# Ch 2\n\nLater Daniel Kahneman wrote again.\n", encoding="utf-8")
                ins = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 12,
                    "method": "tools/call",
                    "params": {"name": "pyanso_inspect", "arguments": {"source_path": str(src_md)}},
                })
                ins_data = json.loads(ins["result"]["content"][0]["text"])
                self.assertIn("Daniel Kahneman", [x["term"] for x in ins_data["recurring_proper_nouns"]])

                qa = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 13,
                    "method": "tools/call",
                    "params": {"name": "pyanso_check_burmese", "arguments": {"target_path": str(out_md)}},
                })
                self.assertEqual(json.loads(qa["result"]["content"][0]["text"])["status"], "pass")

                bad_action = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 14,
                    "method": "tools/call",
                    "params": {"name": "pyanso_publish", "arguments": {"action": "unknown"}},
                })
                self.assertTrue(bad_action["result"]["isError"])

                bad_extract = self._send(proc, {
                    "jsonrpc": "2.0",
                    "id": 15,
                    "method": "tools/call",
                    "params": {"name": "pyanso_extract", "arguments": {"action": "unknown", "source_path": str(src_md)}},
                })
                self.assertTrue(bad_extract["result"]["isError"])
        finally:
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None:
                    pipe.close()
            proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
