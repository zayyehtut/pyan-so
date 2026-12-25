#!/usr/bin/env python3
"""PreToolUse hook: prompt before overwriting files marked human_locked in book_state.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from core.state import is_file_human_locked


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        args = (payload.get("toolCall") or {}).get("args") or {}
        target = args.get("TargetFile") or args.get("targetFile") or ""
        if not target:
            print("{}")
            return 0
        locked, reason = is_file_human_locked(target)
        if locked:
            print(json.dumps({"decision": "ask", "reason": reason}, ensure_ascii=False))
            return 0
    except Exception:
        pass
    print("{}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
