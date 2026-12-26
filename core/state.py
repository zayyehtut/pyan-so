"""Atomic workspace checkpointing, human-edit lock tracking, and wave planning.

Manages `books/<slug>/book_state.json` (100% Python 3.10+ stdlib).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.yaml_io import dumps_yaml

STATE_FILENAME = "book_state.json"
SCHEMA_VERSION = 1
DONE_STATUSES = {"polished", "reviewed", "locked"}


def default_books_root() -> Path:
    """Return configured workspace root (`PYAN_SO_HOME`) or default `./pyan-so`."""
    env_home = os.environ.get("PYAN_SO_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser()
    return Path("pyan-so")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def state_path(book_dir: str | Path) -> Path:
    return Path(book_dir) / STATE_FILENAME


def load_state(book_dir: str | Path) -> dict[str, Any]:
    sp = state_path(book_dir)
    if not sp.exists():
        raise FileNotFoundError(f"Missing {STATE_FILENAME} in {book_dir}")
    return json.loads(sp.read_text(encoding="utf-8"))


def save_state(book_dir: str | Path, data: dict[str, Any]) -> Path:
    """Persist `book_state.json` atomically via temp file + `os.replace`."""
    bdir = Path(book_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _now_iso()
    sp = state_path(bdir)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".book_state_", suffix=".tmp", dir=str(bdir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, sp)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return sp


def find_nearest_book_state(target_path: str | Path) -> tuple[Path, dict[str, Any]] | None:
    """Walk upward from `target_path` looking for `book_state.json`."""
    p = Path(target_path).resolve()
    search_roots = [p] if p.is_dir() else [p.parent]
    for root in search_roots:
        for cur in (root, *root.parents):
            cand = cur / STATE_FILENAME
            if cand.is_file():
                try:
                    return cur, json.loads(cand.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    return None
    return None


def _default_voice_bible(title_en: str, author_en: str) -> str:
    return f"""# Voice Bible — {title_en}

> Author: {author_en}
> Status: **DRAFT (Calibration Gate Pending)** — Do not bulk-translate until approved.

## 1. Burmese Literary Touchstone
- Archetype: *(Choose from `skills/pyan-so-calibrate/references/myanmar-literary-voices.md`)*
- Core Reading Experience: Smooth, natural Burmese that feels originally written for Myanmar readers.

## 2. Narrative vs. Dialogue Register & Numeral Policy
- Narrative Register: *(Mode A `သည်/၏` literary narrative + spoken dialogue | Mode B dignified `တယ်/ရဲ့` editorial | Mode C hybrid quoted `သည်/၏`)*
- Dialogue Register (`"..."`): Living spoken Burmese (never stiff `သည်/၏` inside spoken quotes).
- Numeral Script Policy: *(Lock ONE: Myanmar digits `၀–၉` for fiction/memoir/history | Arabic digits `0–9` for coding/finance/quant — never mix mid-book)*

## 3. Voice & Pronoun Matrix
| Layer / Speaker | Burmese Register | Self Pronoun | Address Pronoun | Tone Notes |
| :--- | :--- | :--- | :--- | :--- |
| Narrator | Modern Literary / Essay | — | Ø / ကိုယ် | Clear, warm, unhurried |

## 4. Terminology Policy (`glossary.json`)
- Keep code/CLI/acronyms pure English (`API`, `JSON`, `GDP`).
- Parenthesize English terms only on first mention of genuine domain concepts.
- Never distort natural Burmese nouns (`သက်ရောက်မှု`, `ဆက်ဆံရေး`, `ယုံကြည်မှု`) to avoid suffix counts.

## 5. Gold Calibration Samples (~200 words each, include dialogue or quote)
### Sample A (Pending User Choice)
*(Insert Sample A here)*

### Sample B (Pending User Choice)
*(Insert Sample B here)*
"""


def _default_glossary() -> dict[str, Any]:
    return {
        "schema_version": 2,
        "entries": [
            {
                "term": "Example Concept",
                "burmese": "နမူနာ အယူအဆ",
                "type": "domain_context",
                "context_hints": ["example"],
                "notes": "Replace with book-specific domain terms and proper names.",
            }
        ],
    }


def _default_release_config(title_en: str, author_en: str, genre: str = "default") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "book": {
            "title_my": title_en,
            "subtitle_my": "",
            "title_en": title_en,
            "author_my": author_en,
            "author_en": author_en,
            "kicker_my": "ဒစ်ဂျစ်တယ် ဘာသာပြန်စာအုပ်",
            "edition_label_my": "မြန်မာဘာသာပြန်",
            "original_year_my": "",
            "genre": genre,
        },
        "theme": {
            "paper": "cream",  # cream (#F9F6F0) | white (#FFFFFF)
            "accent": genre,   # default | fiction | literary | philosophy | psychology | business
            "imprint_colophon": True,
            "page_size": "5.5in 8.5in",
        },
        "cover": {
            "image": "",         # Path to extracted original cover image (embedded as-is, no text overlay); empty -> minimal typographic fallback
            "show_imprint": True,  # Shown on minimal typographic fallback cover when no cover image is set
        },
        "parts": [],
        "exclude_from_release": [
            "အခန်းအနှစ်ချုပ်",
            "ခန့်မှန်းဖတ်ချိန်",
            "⏱",
            "Voice Bible",
            "Glossary",
        ],
    }


def init_book_workspace(
    book_dir: str | Path,
    *,
    title_en: str,
    author_en: str = "",
    source_path: str = "",
    source_format: str = "epub",
    recommended_mode: str = "mode_b",
    genre: str = "default",
    units: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Initialize a transparent git-friendly book workspace."""
    bdir = Path(book_dir)
    for sub in ("packets", "segments", "translated", "release", "assets"):
        (bdir / sub).mkdir(parents=True, exist_ok=True)

    vb = bdir / "voice_bible.md"
    if not vb.exists():
        vb.write_text(_default_voice_bible(title_en, author_en), encoding="utf-8")

    gl = bdir / "glossary.json"
    legacy_gl = bdir / "glossary.yaml"
    if not gl.exists() and not legacy_gl.exists():
        gl.write_text(json.dumps(_default_glossary(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rc = bdir / "release_config.yaml"
    if not rc.exists():
        rc.write_text(dumps_yaml(_default_release_config(title_en, author_en, genre=genre)), encoding="utf-8")

    norm_units: list[dict[str, Any]] = []
    for raw in (units or []):
        uid = str(raw["id"])
        norm_units.append({
            "id": uid,
            "title": raw.get("title", uid),
            "mode": raw.get("mode", recommended_mode),
            "status": raw.get("status", "pending"),
            "source_file": raw.get("source_file", ""),
            "output_file": raw.get("output_file", ""),
            "source_sha256": raw.get("source_sha256", ""),
            "content_sha256": raw.get("content_sha256", ""),
            "glossary_sha256": raw.get("glossary_sha256", ""),
            "human_locked": bool(raw.get("human_locked", False)),
            "notes": raw.get("notes", ""),
        })

    src_hash = ""
    if source_path and Path(source_path).is_file():
        src_hash = sha256_file(source_path)

    state: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "title_en": title_en,
        "author_en": author_en,
        "source_path": str(source_path) if source_path else "",
        "source_format": source_format,
        "source_sha256": src_hash,
        "recommended_mode": recommended_mode,
        "genre": genre,
        "voice_bible_locked": False,
        "glossary_sha256": "",
        "glossary_entry_hashes": {},
        "units": norm_units,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    save_state(bdir, state)
    return state


def update_unit_state(book_dir: str | Path, unit_id: str, **fields: Any) -> dict[str, Any]:
    """Update a unit entry (creating it if absent) and persist atomically."""
    state = load_state(book_dir)
    units = state.setdefault("units", [])
    target = next((u for u in units if u.get("id") == unit_id), None)
    if target is None:
        target = {
            "id": unit_id,
            "title": fields.pop("title", unit_id),
            "mode": fields.pop("mode", state.get("recommended_mode", "mode_b")),
            "status": "pending",
            "source_file": "",
            "output_file": "",
            "source_sha256": "",
            "content_sha256": "",
            "glossary_sha256": "",
            "human_locked": False,
            "notes": "",
        }
        units.append(target)
    target.update(fields)
    src = target.get("source_file")
    if src and "source_sha256" not in fields:
        sp = Path(src)
        if not sp.is_absolute():
            sp = Path(book_dir) / sp
        if sp.is_file():
            target["source_sha256"] = sha256_file(sp)
    out = target.get("output_file")
    if out and "content_sha256" not in fields:
        op = Path(out)
        if not op.is_absolute():
            op = Path(book_dir) / op
        if op.is_file():
            target["content_sha256"] = sha256_file(op)
    save_state(book_dir, state)
    return target


def set_human_lock(book_dir: str | Path, unit_id: str, locked: bool) -> dict[str, Any]:
    return update_unit_state(
        book_dir,
        unit_id,
        human_locked=bool(locked),
        status="locked" if locked else "reviewed",
    )


def lock_voice_bible(book_dir: str | Path, locked: bool = True) -> dict[str, Any]:
    """Atomically toggle `voice_bible_locked` in `book_state.json`."""
    state = load_state(book_dir)
    state["voice_bible_locked"] = bool(locked)
    save_state(book_dir, state)
    return {"book_dir": str(book_dir), "voice_bible_locked": bool(locked)}


def _resolve_in_book(book_dir: Path, raw_path: str) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (book_dir / p)


def is_file_human_locked(target_file: str | Path) -> tuple[bool, str]:
    """Return (locked, reason) if `target_file` is protected in its nearest `book_state.json`."""
    found = find_nearest_book_state(target_file)
    if found is None:
        return False, ""
    book_dir, state = found
    resolved_target = Path(target_file).resolve()
    for unit in state.get("units", []):
        out_raw = unit.get("output_file")
        if not out_raw:
            continue
        if _resolve_in_book(book_dir, out_raw).resolve() == resolved_target:
            if unit.get("human_locked"):
                return True, (
                    f"Unit '{unit.get('id')}' ({out_raw}) is marked human_locked in book_state.json. "
                    "Confirm explicitly before overwriting."
                )
    return False, ""


def plan_work(book_dir: str | Path, *, wave_size: int = 4) -> dict[str, Any]:
    """Compute progress summary, detect manual edits, and propose next wave plan."""
    bdir = Path(book_dir)
    state = load_state(bdir)
    units = state.get("units", [])
    completed: list[str] = []
    locked: list[str] = []
    human_edited: list[dict[str, str]] = []
    pending: list[dict[str, Any]] = []

    for u in units:
        uid = u.get("id", "")
        status = u.get("status", "pending")
        is_locked = bool(u.get("human_locked", False))
        out_raw = u.get("output_file", "")
        recorded_hash = u.get("content_sha256", "")
        edited_now = False
        if out_raw and recorded_hash:
            op = _resolve_in_book(bdir, out_raw)
            if op.is_file():
                actual = sha256_file(op)
                if actual != recorded_hash:
                    edited_now = True
                    human_edited.append({
                        "unit_id": uid,
                        "output_file": out_raw,
                        "recorded_sha256": recorded_hash,
                        "current_sha256": actual,
                        "action": "needs_confirmation_before_overwrite",
                    })
        if is_locked:
            locked.append(uid)
            continue
        if status in DONE_STATUSES:
            completed.append(uid)
            continue
        if not edited_now:
            pending.append({
                "id": uid,
                "title": u.get("title", uid),
                "status": status,
                "mode": u.get("mode", state.get("recommended_mode", "mode_b")),
                "source_file": u.get("source_file", ""),
                "output_file": out_raw,
            })

    total = len(units)
    done_count = len(completed) + len(locked)
    strategy = "done" if not pending else ("sequential" if len(pending) <= 3 else "parallel_waves")
    ws = max(1, int(wave_size))
    waves = [pending[i : i + ws] for i in range(0, len(pending), ws)] if pending else []

    return {
        "book_dir": str(bdir),
        "title_en": state.get("title_en", ""),
        "recommended_mode": state.get("recommended_mode", "mode_b"),
        "voice_bible_locked": bool(state.get("voice_bible_locked", False)),
        "total_units": total,
        "completed_count": done_count,
        "locked_count": len(locked),
        "pending_count": len(pending),
        "human_edited_detected": human_edited,
        "strategy": strategy,
        "waves": waves,
        "next_wave": waves[0] if waves else [],
    }


def _should_skip_bundle_entry(rel_parts: tuple[str, ...]) -> bool:
    if "__pycache__" in rel_parts or ".DS_Store" in rel_parts:
        return True
    if len(rel_parts) >= 2 and rel_parts[0] == "release":
        if rel_parts[1] in ("_pyanso_book.html", "qa_pages"):
            return True
    return False


def bundle_workspace(book_dir: str | Path, out_zip: str | Path | None = None) -> dict[str, Any]:
    """Archive a self-contained book workspace into a single atomic ZIP bundle."""
    bdir = Path(book_dir).resolve()
    if not bdir.is_dir():
        raise FileNotFoundError(f"Book workspace directory not found: {bdir}")
    dest = Path(out_zip).resolve() if out_zip else (bdir.parent / f"{bdir.name}_workspace.zip")
    dest.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(bdir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(bdir)
            if _should_skip_bundle_entry(rel.parts):
                continue
            if path.resolve() == dest:
                continue
            arcname = f"{bdir.name}/{rel.as_posix()}"
            zf.write(path, arcname=arcname)
            count += 1

    return {
        "book_dir": str(bdir),
        "bundle_path": str(dest),
        "file_count": count,
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
    }


def unbundle_workspace(zip_path: str | Path, dest_dir: str | Path | None = None) -> dict[str, Any]:
    """Safely extract a workspace ZIP bundle (strict Zip Slip protection)."""
    zp = Path(zip_path).resolve()
    if not zp.is_file():
        raise FileNotFoundError(f"Bundle archive not found: {zp}")
    dest_root = (Path(dest_dir) if dest_dir else default_books_root()).resolve()
    dest_root.mkdir(parents=True, exist_ok=True)

    count = 0
    top_dirs: set[str] = set()
    state_parents: list[Path] = []
    with zipfile.ZipFile(zp, "r") as zf:
        for info in zf.infolist():
            member_name = info.filename
            if member_name.startswith(("/", "\\")):
                raise ValueError(f"Unsafe absolute path in bundle archive: {member_name}")
            parts = Path(member_name).parts
            if ".." in parts:
                raise ValueError(f"Unsafe path traversal in bundle archive: {member_name}")
            target = (dest_root / member_name).resolve()
            if not target.is_relative_to(dest_root):
                raise ValueError(f"Bundle member escapes destination directory: {member_name}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            count += 1
            if parts:
                top_dirs.add(parts[0])
            if target.name == STATE_FILENAME:
                state_parents.append(target.parent)

    if state_parents:
        book_dir = sorted(state_parents, key=lambda p: len(p.parts))[0]
    elif len(top_dirs) == 1:
        book_dir = dest_root / next(iter(top_dirs))
    else:
        book_dir = dest_root

    return {
        "bundle_path": str(zp),
        "dest_dir": str(dest_root),
        "book_dir": str(book_dir),
        "file_count": count,
        "has_state": (book_dir / STATE_FILENAME).is_file(),
    }

