"""Subprocess tests verifying strict camelCase protojson contracts for all 3 hooks."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.state import init_book_workspace, set_human_lock


class TestHooks(unittest.TestCase):
    def _run_hook(self, rel_script: str, payload: dict) -> dict:
        res = subprocess.run(
            [sys.executable, str(ROOT / rel_script)],
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return json.loads(res.stdout.strip())

    def test_guard_human_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "book"
            init_book_workspace(
                bdir,
                title_en="Hook Book",
                units=[
                    {"id": "s01", "source_file": "packets/s01.md", "output_file": "translated/s01_my.md"},
                    {"id": "s02", "source_file": "packets/s02.md", "output_file": "translated/s02_my.md"},
                ],
            )
            f1 = bdir / "translated" / "s01_my.md"
            f2 = bdir / "translated" / "s02_my.md"
            f1.write_text("Locked.", encoding="utf-8")
            f2.write_text("Unlocked.", encoding="utf-8")
            set_human_lock(bdir, "s01", True)

            locked_resp = self._run_hook("hooks/guard_human_lock.py", {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(f1)}},
            })
            self.assertEqual(locked_resp.get("decision"), "ask")
            self.assertIn("human_locked", locked_resp.get("reason", ""))

            unlocked_resp = self._run_hook("hooks/guard_human_lock.py", {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(f2)}},
            })
            self.assertEqual(unlocked_resp, {})

    def test_post_write_qa(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "book"
            init_book_workspace(
                bdir,
                title_en="QA Book",
                units=[{"id": "s01", "source_file": "packets/s01.md", "output_file": "translated/s01_my.md"}],
            )
            out_f = bdir / "translated" / "s01_my.md"
            out_f.write_text("၂ဝ၂၆ ခုနှစ် ဝဝကြီး။\n", encoding="utf-8")
            bad = self._run_hook("hooks/post_write_qa.py", {
                "hookEventName": "PostToolUse",
                "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(out_f)}},
            })
            self.assertIn("overwriteResult", bad)
            self.assertIn("V11.zawgyi_zero", bad["overwriteResult"])

            out_f.write_text("၂၀၂၆ ခုနှစ် ဝဝကြီး။\n", encoding="utf-8")
            clean = self._run_hook("hooks/post_write_qa.py", {
                "hookEventName": "PostToolUse",
                "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(out_f)}},
            })
            self.assertEqual(clean, {})

    def test_workspace_context_debounced(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "book"
            art = Path(td) / "artifacts"
            init_book_workspace(
                bdir,
                title_en="Resume Book",
                units=[{"id": "s01", "title": "Intro", "output_file": "translated/s01_my.md"}],
            )
            # invocationNum != 0 must no-op
            noop = self._run_hook("hooks/workspace_context.py", {
                "hookEventName": "PreInvocation",
                "invocationNum": 2,
                "cwd": str(bdir),
                "conversationId": "c1",
                "artifactDirectoryPath": str(art),
            })
            self.assertEqual(noop, {})

            first = self._run_hook("hooks/workspace_context.py", {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "cwd": str(bdir),
                "conversationId": "c1",
                "artifactDirectoryPath": str(art),
            })
            self.assertIn("injectSteps", first)
            msg = first["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("Resume Book", msg)

            # Second identical call in same conversation must debounce to {}
            second = self._run_hook("hooks/workspace_context.py", {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "cwd": str(bdir),
                "conversationId": "c1",
                "artifactDirectoryPath": str(art),
            })
            self.assertEqual(second, {})

            # Also verify discovery under ./pyan-so/<slug>/
            ws_root = Path(td) / "proj"
            nested = ws_root / "pyan-so" / "my-book"
            init_book_workspace(
                nested,
                title_en="Nested Book",
                units=[{"id": "s01", "title": "Ch 1", "output_file": "translated/s01_my.md"}],
            )
            found = self._run_hook("hooks/workspace_context.py", {
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "cwd": str(ws_root),
                "conversationId": "c2",
                "artifactDirectoryPath": str(art),
            })
            self.assertIn("Nested Book", found["injectSteps"][0]["systemMessage"]["systemMessage"])


if __name__ == "__main__":
    unittest.main()
