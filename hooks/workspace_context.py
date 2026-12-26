#!/usr/bin/env python3
"""PreInvocation hook: debounced 2-line resume banner when cwd has an active book_state.json."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from core.state import STATE_FILENAME, plan_work


def _find_active_book_dir(cwd: str) -> Path | None:
    root = Path(cwd)
    if (root / STATE_FILENAME).is_file():
        return root
    candidates: list[Path] = []
    env_home = os.environ.get("PYAN_SO_HOME", "").strip()
    if env_home:
        candidates.append(Path(env_home).expanduser())
    candidates.extend([root / "pyan-so", root / "books"])
    for search_dir in candidates:
        if search_dir.is_dir():
            cands = sorted(search_dir.glob(f"*/{STATE_FILENAME}"), key=lambda p: p.stat().st_mtime, reverse=True)
            if cands:
                return cands[0].parent
    return None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if int(payload.get("invocationNum", -1)) != 0:
            print("{}")
            return 0
        cwd = payload.get("cwd") or ""
        if not cwd:
            print("{}")
            return 0
        book_dir = _find_active_book_dir(cwd)
        if book_dir is None:
            print("{}")
            return 0

        plan = plan_work(book_dir)
        if plan["total_units"] == 0 or plan["pending_count"] == 0:
            print("{}")
            return 0

        conv_id = payload.get("conversationId") or "default"
        art_dir = payload.get("artifactDirectoryPath")
        bucket = f"{book_dir}:{plan['completed_count']}/{plan['total_units']}:{plan['pending_count']}"
        if art_dir:
            scratch = Path(art_dir) / "scratch"
            scratch.mkdir(parents=True, exist_ok=True)
            st_file = scratch / ".pyanso_hook_state.json"
            try:
                seen = json.loads(st_file.read_text(encoding="utf-8")) if st_file.is_file() else {}
            except (OSError, json.JSONDecodeError):
                seen = {}
            if seen.get(conv_id) == bucket:
                print("{}")
                return 0
            seen[conv_id] = bucket
            st_file.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")

        next_ids = ", ".join(u["id"] for u in plan["next_wave"][:3])
        msg = (
            f"ပြန်ဆို (Pyan So) active book: \"{plan['title_en']}\" "
            f"({plan['completed_count']}/{plan['total_units']} done, {plan['pending_count']} pending, "
            f"voice_locked={plan['voice_bible_locked']}). Next ({plan['strategy']}): {next_ids}."
        )
        out = {
            "injectSteps": [{"systemMessage": {"systemMessage": msg}}],
            "terminationBehavior": "",
        }
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Exception:
        print("{}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
