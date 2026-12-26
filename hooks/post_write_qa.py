#!/usr/bin/env python3
"""PostToolUse hook: run fast objective Burmese QA after writing translated outputs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from core.glossary import resolve_glossary_path
from core.qa import check_file
from core.state import find_nearest_book_state


def _is_qa_target(target_path: Path) -> bool:
    parts = target_path.parts
    name = target_path.name
    if "translated" in parts and name.endswith("_my.md"):
        return True
    if "segments" in parts and name.endswith(".my.json"):
        return True
    return False


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if payload.get("error"):
            print("{}")
            return 0
        args = (payload.get("toolCall") or {}).get("args") or {}
        raw_target = args.get("TargetFile") or args.get("targetFile") or ""
        if not raw_target:
            print("{}")
            return 0
        tp = Path(raw_target)
        if not tp.is_file() or not _is_qa_target(tp):
            print("{}")
            return 0
        found = find_nearest_book_state(tp)
        if found is None:
            print("{}")
            return 0
        book_dir, state = found

        src_path = None
        if tp.name.endswith(".my.json"):
            cand = Path(str(tp).replace(".my.json", ".source.json"))
            if cand.is_file():
                src_path = cand
        else:
            for unit in state.get("units", []):
                out_raw = unit.get("output_file", "")
                if not out_raw:
                    continue
                op = Path(out_raw) if Path(out_raw).is_absolute() else (book_dir / out_raw)
                if op.resolve() == tp.resolve() and unit.get("source_file"):
                    sp = Path(unit["source_file"])
                    if not sp.is_absolute():
                        sp = book_dir / sp
                    if sp.is_file():
                        src_path = sp
                    break

        gpath = resolve_glossary_path(book_dir)
        report = check_file(
            tp,
            source_path=src_path,
            glossary_path=gpath if gpath.is_file() else None,
            in_place=False,
        )
        if report.get("status") == "pass":
            print("{}")
            return 0

        issues: list[str] = []
        for hf in report.get("hard_fails", [])[:5]:
            loc = f"L{hf['line']}" if "line" in hf else hf.get("segment", "")
            issues.append(f"{hf['rule']} ({loc}): {hf.get('excerpt', '')}")
        par = report.get("turn_parity")
        if par and not par.get("match"):
            issues.append(
                f"turn_parity mismatch: burmese={par['burmese_turns']} vs source={par['source_turns']}"
            )
        msg = (
            f"File saved to {tp.name}, BUT ပြန်ဆို QA found issues requiring fix:\n- "
            + "\n- ".join(issues)
        )
        print(json.dumps({"overwriteResult": msg}, ensure_ascii=False))
        return 0
    except Exception:
        print("{}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
