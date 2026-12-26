"""Typed glossary engine, active-term slicer, and glossary-change impact tracker.

Inspired by Tolmach (typed rules) and translate-book (chunk impact tracking),
with TransAgents-style Addition-by-Subtraction discipline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from core.state import load_state, save_state, sha256_text
from core.yaml_io import dumps_yaml, loads_yaml

DEFAULT_GLOSSARY_FILENAME = "glossary.json"
LEGACY_GLOSSARY_FILENAME = "glossary.yaml"
VALID_GLOSSARY_TYPES = ("exact", "domain_context", "character_voice", "phrase_callback")


def resolve_glossary_path(book_dir: str | Path, glossary_path: str | Path | None = None) -> Path:
    """Resolve glossary path: explicit arg, then glossary.json, then legacy glossary.yaml."""
    if glossary_path:
        return Path(glossary_path)
    bdir = Path(book_dir)
    json_p = bdir / DEFAULT_GLOSSARY_FILENAME
    if json_p.is_file():
        return json_p
    yaml_p = bdir / LEGACY_GLOSSARY_FILENAME
    if yaml_p.is_file():
        return yaml_p
    return json_p


def _normalize_entry(raw: dict[str, Any]) -> dict[str, Any] | None:
    term = str(raw.get("term", raw.get("english", ""))).strip()
    burmese = str(raw.get("burmese", raw.get("myanmar", ""))).strip()
    if not term or not burmese:
        return None
    gtype = str(raw.get("type", "exact")).strip().lower()
    if gtype not in VALID_GLOSSARY_TYPES:
        gtype = "exact"
    hints_raw = raw.get("context_hints", [])
    if isinstance(hints_raw, str):
        hints = [h.strip() for h in hints_raw.split(",") if h.strip()]
    elif isinstance(hints_raw, list):
        hints = [str(h).strip() for h in hints_raw if str(h).strip()]
    else:
        hints = []
    notes_val = raw.get("notes")
    if notes_val is None:
        notes_val = raw.get("note", "")
    return {
        "term": term,
        "burmese": burmese,
        "type": gtype,
        "context_hints": hints,
        "notes": str(notes_val).strip(),
    }


def _parse_markdown_glossary(raw_text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in raw_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not cells or all(re.fullmatch(r":?-+:?", c or "") for c in cells):
                continue
            if len(cells) >= 2:
                en, my = cells[0], cells[1]
                notes = cells[2] if len(cells) > 2 else ""
                if en.lower() in {"english", "term", "source", "english term", "english concept", "name"}:
                    continue
                entry = _normalize_entry({"term": en, "burmese": my, "type": "exact", "notes": notes})
                if entry:
                    entries.append(entry)
        elif "->" in s:
            left, right = s.split("->", 1)
            entry = _normalize_entry({"term": left, "burmese": right, "type": "exact"})
            if entry:
                entries.append(entry)
    return entries


def load_glossary(path: str | Path | None) -> list[dict[str, Any]]:
    """Load typed `glossary.json` (preferred), legacy `glossary.yaml`, or Markdown table."""
    if not path:
        return []
    p = Path(path)
    if not p.is_file():
        return []
    raw = p.read_text(encoding="utf-8")
    if not raw.strip():
        return []
    suffix = p.suffix.lower()
    if suffix == ".json":
        data = json.loads(raw)
        raw_list = data.get("entries", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        return [norm for item in raw_list if isinstance(item, dict) and (norm := _normalize_entry(item)) is not None]
    if suffix in (".yaml", ".yml"):
        data = loads_yaml(raw)
        if isinstance(data, dict):
            raw_list = data.get("entries", [])
        elif isinstance(data, list):
            raw_list = data
        else:
            raw_list = []
        out: list[dict[str, Any]] = []
        for item in raw_list:
            if isinstance(item, dict):
                norm = _normalize_entry(item)
                if norm:
                    out.append(norm)
        return out
    return _parse_markdown_glossary(raw)


def save_glossary(path: str | Path, entries: list[dict[str, Any]]) -> Path:
    p = Path(path)
    normalized = [n for item in entries if (n := _normalize_entry(item)) is not None]
    if p.suffix.lower() in (".yaml", ".yml"):
        p.write_text(dumps_yaml({"schema_version": 1, "entries": normalized}), encoding="utf-8")
    else:
        p.write_text(
            json.dumps({"schema_version": 2, "entries": normalized}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return p


def _term_pattern(term: str) -> re.Pattern[str]:
    esc = re.escape(term.strip())
    if re.match(r"^[A-Za-z0-9]", term) and re.search(r"[A-Za-z0-9]$", term):
        return re.compile(rf"(?<![A-Za-z0-9]){esc}(?![A-Za-z0-9])", re.IGNORECASE)
    return re.compile(esc, re.IGNORECASE)


def term_present(entry: dict[str, Any], source_text: str) -> bool:
    """Return True if a typed glossary entry applies to `source_text`."""
    if not source_text:
        return False
    term = entry["term"]
    if not _term_pattern(term).search(source_text):
        return False
    if entry.get("type") == "domain_context":
        hints = entry.get("context_hints") or []
        if hints:
            return any(_term_pattern(h).search(source_text) for h in hints)
    return True


def slice_active_glossary(entries: list[dict[str, Any]], source_text: str) -> list[dict[str, Any]]:
    """Filter glossary entries down to terms genuinely active in `source_text`."""
    return [e for e in entries if term_present(e, source_text)]


def format_glossary_markdown(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return "_No active glossary terms in this session._\n"
    lines = [
        "| English | Burmese | Rule Type | Notes |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for e in entries:
        notes = e.get("notes", "")
        hints = e.get("context_hints") or []
        if hints:
            hint_str = "Hints: " + ", ".join(hints)
            notes = f"{notes} ({hint_str})".strip() if notes else hint_str
        lines.append(f"| {e['term']} | {e['burmese']} | `{e['type']}` | {notes} |")
    return "\n".join(lines) + "\n"


def compute_glossary_hashes(entries: list[dict[str, Any]]) -> tuple[dict[str, str], str]:
    """Return (per_term_hashes, overall_glossary_sha256)."""
    per_term: dict[str, str] = {}
    for e in sorted(entries, key=lambda x: x["term"].lower()):
        key = e["term"].lower()
        canonical = json.dumps(e, ensure_ascii=False, sort_keys=True)
        per_term[key] = sha256_text(canonical)
    overall = sha256_text(json.dumps(per_term, ensure_ascii=False, sort_keys=True))
    return per_term, overall


def snapshot_glossary_state(book_dir: str | Path, glossary_path: str | Path | None = None) -> dict[str, Any]:
    """Record current glossary hashes into `book_state.json` after syncing."""
    bdir = Path(book_dir)
    gp = resolve_glossary_path(bdir, glossary_path)
    entries = load_glossary(gp)
    per_term, overall = compute_glossary_hashes(entries)
    state = load_state(bdir)
    state["glossary_sha256"] = overall
    state["glossary_entry_hashes"] = per_term
    save_state(bdir, state)
    return {"glossary_sha256": overall, "entry_count": len(entries)}


def _read_source_text(path: Path) -> str:
    if not path.is_file():
        return ""
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            segs = data.get("segments", [])
            return "\n".join(str(s.get("text", "")) for s in segs)
        except (OSError, json.JSONDecodeError):
            return ""
    return path.read_text(encoding="utf-8")


def glossary_impact(book_dir: str | Path, glossary_path: str | Path | None = None) -> dict[str, Any]:
    """Compare current glossary (`glossary.json` or legacy `.yaml`) with snapshot and list affected units."""
    bdir = Path(book_dir)
    gp = resolve_glossary_path(bdir, glossary_path)
    entries = load_glossary(gp)
    current_map, overall = compute_glossary_hashes(entries)
    state = load_state(bdir)
    old_map: dict[str, str] = state.get("glossary_entry_hashes", {}) or {}

    by_key = {e["term"].lower(): e for e in entries}
    changed_keys: list[str] = []
    removed_keys: list[str] = []
    for k, h in current_map.items():
        if old_map.get(k) != h:
            changed_keys.append(k)
    for k in old_map:
        if k not in current_map:
            removed_keys.append(k)

    changed_entries = [by_key[k] for k in changed_keys]
    affected_units: list[dict[str, Any]] = []
    if changed_entries:
        for u in state.get("units", []):
            if u.get("status", "pending") == "pending" and not u.get("output_file"):
                continue
            src_raw = u.get("source_file", "")
            if not src_raw:
                continue
            src_path = Path(src_raw) if Path(src_raw).is_absolute() else (bdir / src_raw)
            src_text = _read_source_text(src_path)
            if not src_text:
                continue
            matched = [e["term"] for e in changed_entries if term_present(e, src_text)]
            if matched:
                affected_units.append({
                    "unit_id": u.get("id", ""),
                    "output_file": u.get("output_file", ""),
                    "status": u.get("status", ""),
                    "human_locked": bool(u.get("human_locked", False)),
                    "matched_terms": matched,
                })

    return {
        "book_dir": str(bdir),
        "glossary_path": str(gp),
        "glossary_sha256": overall,
        "previous_glossary_sha256": state.get("glossary_sha256", ""),
        "changed_terms": [
            {
                "term": by_key[k]["term"],
                "burmese": by_key[k]["burmese"],
                "type": by_key[k]["type"],
                "change": "added" if k not in old_map else "modified",
            }
            for k in changed_keys
        ],
        "removed_terms": removed_keys,
        "affected_units": affected_units,
    }
