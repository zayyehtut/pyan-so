"""Subprocess JSON-RPC 2.0 tests for mcp/server.py (100% stdlib stdio MCP)."""

from __future__ import annotations

import json
import subprocess
import sys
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

    def test_handshake_tools_list_and_doctor_call(self) -> None:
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
            self._send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

            tlist = self._send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t["name"] for t in tlist["result"]["tools"]]
            self.assertEqual(len(names), 10)
            for expected in (
                "pyanso_doctor", "pyanso_inspect", "pyanso_init_book", "pyanso_plan_work",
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
        finally:
            if proc.stdin:
                proc.stdin.close()
            proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
