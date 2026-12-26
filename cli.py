#!/usr/bin/env python3
"""cli.py — Standalone CLI for ပြန်ဆို (Pyan So).

100% Python 3.10+ stdlib at top level. Works identically under pyenv, venv,
or system Python. Exposes all 16 explicit subcommands including `bundle` and `unbundle`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Ensure plugin root is importable when invoked from any cwd
_PLUGIN_ROOT = Path(__file__).resolve().parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from core.env import check_environment
from core.glossary import glossary_impact, snapshot_glossary_state
from core.qa import check_file
from core.state import (
    bundle_workspace,
    init_book_workspace,
    lock_voice_bible,
    plan_work,
    set_human_lock,
    unbundle_workspace,
    update_unit_state,
)


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def cmd_doctor(args: argparse.Namespace) -> int:
    _emit(check_environment(), args.json)
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    from core.ingest import inspect_book
    _emit(inspect_book(args.source), args.json)
    return 0


def cmd_init_book(args: argparse.Namespace) -> int:
    units = []
    if args.units_json:
        units = json.loads(Path(args.units_json).read_text(encoding="utf-8"))
    state = init_book_workspace(
        args.book_dir,
        title_en=args.title,
        author_en=args.author or "",
        source_path=args.source or "",
        source_format=args.source_format or "epub",
        recommended_mode=args.mode or "mode_b",
        genre=args.genre or "default",
        units=units,
    )
    _emit(state, args.json)
    return 0


def cmd_plan_work(args: argparse.Namespace) -> int:
    _emit(plan_work(args.book_dir, wave_size=args.wave_size), args.json)
    return 0


def cmd_update_unit(args: argparse.Namespace) -> int:
    fields: dict[str, Any] = {}
    for key in ("status", "title", "mode", "source_file", "output_file", "notes"):
        val = getattr(args, key, None)
        if val is not None:
            fields[key] = val
    _emit(update_unit_state(args.book_dir, args.unit_id, **fields), args.json)
    return 0


def cmd_lock_unit(args: argparse.Namespace) -> int:
    _emit(set_human_lock(args.book_dir, args.unit_id, locked=not args.unlock), args.json)
    return 0


def cmd_lock_voice_bible(args: argparse.Namespace) -> int:
    _emit(lock_voice_bible(args.book_dir, locked=not args.unlock), args.json)
    return 0


def cmd_extract_cover(args: argparse.Namespace) -> int:
    from core.ingest import extract_epub_cover
    _emit(extract_epub_cover(args.source, args.out_dir), args.json)
    return 0


def cmd_extract_session(args: argparse.Namespace) -> int:
    from core.ingest import extract_session_packet
    chapters = [int(x.strip()) for x in args.chapters.split(",") if x.strip()] if args.chapters else None
    res = extract_session_packet(
        args.source,
        chapters=chapters,
        title=args.title or "Session",
        voice_bible_path=args.voice_bible,
        glossary_path=args.glossary,
        source_out=args.source_out,
        packet_out=args.out,
        extract_images_dir=args.extract_images_dir,
    )
    _emit(res, args.json)
    return 0


def cmd_extract_segments(args: argparse.Namespace) -> int:
    from core.ingest import extract_epub_segments
    indices = [int(x.strip()) for x in args.spine.split(",") if x.strip()] if args.spine else None
    res = extract_epub_segments(args.source, args.out_dir, spine_indices=indices)
    _emit(res, args.json)
    return 0


def cmd_check_burmese(args: argparse.Namespace) -> int:
    res = check_file(
        args.target,
        source_path=args.source,
        glossary_path=args.glossary,
        in_place=args.in_place,
    )
    _emit(res, args.json)
    return 0 if res.get("status") == "pass" else 1


def cmd_glossary_impact(args: argparse.Namespace) -> int:
    if args.snapshot:
        res = snapshot_glossary_state(args.book_dir, args.glossary)
    else:
        res = glossary_impact(args.book_dir, args.glossary)
    _emit(res, args.json)
    return 0


def cmd_splice_epub(args: argparse.Namespace) -> int:
    from core.epub_splicer import splice_epub
    toc_map = json.loads(Path(args.toc_json).read_text(encoding="utf-8")) if args.toc_json else None
    res = splice_epub(
        args.source_epub,
        args.segments_dir,
        args.output_epub,
        title_my=args.title_my,
        toc_translations=toc_map,
        genre=args.genre or "default",
        embed_fonts=not args.no_fonts,
        cover_image=args.cover_image,
    )
    _emit(res, args.json)
    return 0


def cmd_bundle(args: argparse.Namespace) -> int:
    _emit(bundle_workspace(args.book_dir, out_zip=args.out), args.json)
    return 0


def cmd_unbundle(args: argparse.Namespace) -> int:
    _emit(unbundle_workspace(args.zip_path, dest_dir=args.dest), args.json)
    return 0


def cmd_bind_release(args: argparse.Namespace) -> int:
    from core.pdf_binder import bind_release
    res = bind_release(
        args.config,
        build_pdf=not args.epub_only,
        build_epub=not args.pdf_only,
        render_qa=args.qa_pngs,
    )
    _emit(res, args.json)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pyan-so", description="ပြန်ဆို (Pyan So) Burmese book translation & publishing CLI")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="Check Python, WeasyPrint, PIL, pdftoppm, and Myanmar fonts")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_doctor)

    ins = sub.add_parser("inspect", help="Inspect EPUB/MD/TXT structure, proper nouns, and recommended mode")
    ins.add_argument("source")
    ins.add_argument("--json", action="store_true")
    ins.set_defaults(func=cmd_inspect)

    ib = sub.add_parser("init-book", help="Initialize transparent book workspace")
    ib.add_argument("book_dir")
    ib.add_argument("--title", required=True)
    ib.add_argument("--author", default="")
    ib.add_argument("--source", default="")
    ib.add_argument("--source-format", default="epub")
    ib.add_argument("--mode", default="mode_b", choices=["mode_a", "mode_b", "both"])
    ib.add_argument("--genre", default="default")
    ib.add_argument("--units-json", default=None)
    ib.add_argument("--json", action="store_true")
    ib.set_defaults(func=cmd_init_book)

    pw = sub.add_parser("plan-work", help="Show progress, detect manual edits, and plan next wave")
    pw.add_argument("book_dir")
    pw.add_argument("--wave-size", type=int, default=4)
    pw.add_argument("--json", action="store_true")
    pw.set_defaults(func=cmd_plan_work)

    uu = sub.add_parser("update-unit", help="Atomically update a unit in book_state.json and recompute hashes")
    uu.add_argument("book_dir")
    uu.add_argument("unit_id")
    uu.add_argument("--status", default=None)
    uu.add_argument("--title", default=None)
    uu.add_argument("--mode", default=None)
    uu.add_argument("--source-file", default=None)
    uu.add_argument("--output-file", default=None)
    uu.add_argument("--notes", default=None)
    uu.add_argument("--json", action="store_true")
    uu.set_defaults(func=cmd_update_unit)

    lu = sub.add_parser("lock-unit", help="Toggle human_locked protection on a unit")
    lu.add_argument("book_dir")
    lu.add_argument("unit_id")
    lu.add_argument("--unlock", action="store_true")
    lu.add_argument("--json", action="store_true")
    lu.set_defaults(func=cmd_lock_unit)

    lv = sub.add_parser("lock-voice-bible", help="Lock or unlock voice_bible_locked in book_state.json")
    lv.add_argument("book_dir")
    lv.add_argument("--unlock", action="store_true")
    lv.add_argument("--json", action="store_true")
    lv.set_defaults(func=cmd_lock_voice_bible)

    bu = sub.add_parser("bundle", help="Archive a book workspace into a single atomic ZIP bundle")
    bu.add_argument("book_dir")
    bu.add_argument("--out", default=None, help="Destination ZIP path")
    bu.add_argument("--json", action="store_true")
    bu.set_defaults(func=cmd_bundle)

    ub = sub.add_parser("unbundle", help="Safely extract a workspace ZIP bundle (Zip Slip protected)")
    ub.add_argument("zip_path")
    ub.add_argument("--dest", default=None, help="Destination root directory (default: $PYAN_SO_HOME or ./pyan-so)")
    ub.add_argument("--json", action="store_true")
    ub.set_defaults(func=cmd_unbundle)

    ec = sub.add_parser("extract-cover", help="Extract original EPUB cover image to embed as-is in Mode B releases")
    ec.add_argument("source")
    ec.add_argument("out_dir")
    ec.add_argument("--json", action="store_true")
    ec.set_defaults(func=cmd_extract_cover)

    es = sub.add_parser("extract-session", help="Bundle chapters + Voice Bible + active glossary (Mode B)")
    es.add_argument("source")
    es.add_argument("--chapters", default=None, help="Comma-separated chapter indices")
    es.add_argument("--title", default="Session")
    es.add_argument("--voice-bible", default=None)
    es.add_argument("--glossary", default=None)
    es.add_argument("--source-out", default=None)
    es.add_argument("--out", default=None)
    es.add_argument("--extract-images-dir", default=None)
    es.add_argument("--json", action="store_true")
    es.set_defaults(func=cmd_extract_session)

    eg = sub.add_parser("extract-segments", help="Extract lossless XHTML DOM segment JSONs (Mode A)")
    eg.add_argument("source")
    eg.add_argument("out_dir")
    eg.add_argument("--spine", default=None, help="Comma-separated spine indices")
    eg.add_argument("--json", action="store_true")
    eg.set_defaults(func=cmd_extract_segments)

    ck = sub.add_parser("check-burmese", help="Run objective Burmese QA + V14 anti-summary guard (no score gate)")
    ck.add_argument("target")
    ck.add_argument("--source", default=None)
    ck.add_argument("--glossary", default=None)
    ck.add_argument("--in-place", action="store_true")
    ck.add_argument("--json", action="store_true")
    ck.set_defaults(func=cmd_check_burmese)

    gi = sub.add_parser("glossary-impact", help="Detect changed glossary entries and affected chunks")
    gi.add_argument("book_dir")
    gi.add_argument("--glossary", default=None)
    gi.add_argument("--snapshot", action="store_true", help="Record current glossary hashes into book_state.json")
    gi.add_argument("--json", action="store_true")
    gi.set_defaults(func=cmd_glossary_impact)

    sp = sub.add_parser("splice-epub", help="Splice translated segment JSONs back into original EPUB (Mode A)")
    sp.add_argument("source_epub")
    sp.add_argument("segments_dir")
    sp.add_argument("output_epub")
    sp.add_argument("--title-my", default=None)
    sp.add_argument("--toc-json", default=None)
    sp.add_argument("--genre", default="default")
    sp.add_argument("--no-fonts", action="store_true")
    sp.add_argument("--cover-image", default=None, help="Optional custom cover image PNG/JPG to swap into EPUB")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_splice_epub)

    br = sub.add_parser("bind-release", help="Compile print-grade Pyan So PDF and/or Clean EPUB 3 (Mode B)")
    br.add_argument("config", help="Path to release_config.yaml")
    br.add_argument("--pdf-only", action="store_true")
    br.add_argument("--epub-only", action="store_true")
    br.add_argument("--qa-pngs", action="store_true")
    br.add_argument("--json", action="store_true")
    br.set_defaults(func=cmd_bind_release)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
