#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for ပြန်ဆို (Pyan So).

100% Python 3.10+ stdlib JSON-RPC 2.0 over stdio. Supports newline-delimited
JSON (standard MCP stdio) and `Content-Length:` framed messages. Logs strictly
to stderr so stdout remains pure JSON-RPC.
"""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from core.env import check_environment
from core.epub_splicer import splice_epub
from core.glossary import glossary_impact, snapshot_glossary_state
from core.ingest import extract_epub_cover, extract_epub_segments, extract_session_packet, inspect_book
from core.pdf_binder import bind_release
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

SERVER_INFO = {
    "name": "pyan-so",
    "version": "1.2.0",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "pyanso_doctor",
        "description": "Verify Python runtime, WeasyPrint binary path, PIL, pdftoppm, Myanmar fonts, and optional epubcheck.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pyanso_inspect",
        "description": "Inspect EPUB 2/3 or Markdown/TXT structure, complexity metrics, cover detection, recurring proper nouns across chapters (zero LLM tokens), and recommended publishing mode.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_path": {"type": "string", "description": "Path to EPUB, Markdown, or TXT source file."},
            },
            "required": ["source_path"],
        },
    },
    {
        "name": "pyanso_state",
        "description": "Manage book workspace state atomically (book_state.json, glossary.json, SHA-256 locks, and 1-file ZIP bundles). Choose `action`: init | plan | update_unit | lock_unit | lock_voice_bible | glossary_impact | bundle | unbundle.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "init",
                        "plan",
                        "update_unit",
                        "lock_unit",
                        "lock_voice_bible",
                        "glossary_impact",
                        "bundle",
                        "unbundle",
                    ],
                },
                "book_dir": {"type": "string"},
                "title_en": {"type": "string"},
                "author_en": {"type": "string"},
                "source_path": {"type": "string"},
                "source_format": {"type": "string"},
                "recommended_mode": {"type": "string", "enum": ["mode_a", "mode_b", "both"]},
                "genre": {"type": "string"},
                "units": {"type": "array", "items": {"type": "object"}},
                "wave_size": {"type": "integer", "minimum": 1, "default": 4},
                "unit_id": {"type": "string"},
                "status": {"type": "string"},
                "title": {"type": "string"},
                "mode": {"type": "string"},
                "source_file": {"type": "string"},
                "output_file": {"type": "string"},
                "notes": {"type": "string"},
                "locked": {"type": "boolean", "default": True},
                "glossary_path": {"type": "string"},
                "snapshot": {"type": "boolean", "default": False},
                "out_zip": {"type": "string"},
                "zip_path": {"type": "string"},
                "dest_dir": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "pyanso_extract",
        "description": "Extract book assets or translation inputs from source EPUB/MD/TXT. Choose `action`: cover (extract original cover as-is) | session (Mode B packet + active glossary + figures) | segments (Mode A lossless XHTML DOM JSONs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["cover", "session", "segments"]},
                "source_path": {"type": "string"},
                "out_dir": {"type": "string"},
                "chapters": {"type": "array", "items": {"type": "integer"}},
                "title": {"type": "string"},
                "voice_bible_path": {"type": "string"},
                "glossary_path": {"type": "string"},
                "source_out": {"type": "string"},
                "packet_out": {"type": "string"},
                "extract_images_dir": {"type": "string"},
                "spine_indices": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["action", "source_path"],
        },
    },
    {
        "name": "pyanso_check_burmese",
        "description": "Run objective Burmese technical QA (Unicode NFC, Zawgyi, fixed Zawgyi-zero, stray *, speaker-turn/placeholder parity, V14 anti-summary guard, typed glossary). Zero numeric score gate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_path": {"type": "string"},
                "source_path": {"type": "string"},
                "glossary_path": {"type": "string"},
                "in_place": {"type": "boolean", "default": False},
            },
            "required": ["target_path"],
        },
    },
    {
        "name": "pyanso_publish",
        "description": "Compile reader-ready Burmese editions. Choose `action`: splice_epub (Mode A lossless XHTML EPUB splice) | bind_release (Mode B print-grade PDF + Clean Reflowable EPUB 3).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["splice_epub", "bind_release"]},
                "source_epub": {"type": "string"},
                "segments_dir": {"type": "string"},
                "output_epub": {"type": "string"},
                "title_my": {"type": "string"},
                "toc_translations": {"type": "object"},
                "genre": {"type": "string"},
                "embed_fonts": {"type": "boolean", "default": True},
                "cover_image": {"type": "string"},
                "config_path": {"type": "string"},
                "build_pdf": {"type": "boolean", "default": True},
                "build_epub": {"type": "boolean", "default": True},
                "render_qa": {"type": "boolean", "default": False},
            },
            "required": ["action"],
        },
    },
]


def _dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "pyanso_doctor":
        return check_environment()
    if name == "pyanso_inspect":
        return inspect_book(args["source_path"])
    if name == "pyanso_state":
        action = args.get("action", "")
        if action == "init":
            return init_book_workspace(
                args["book_dir"],
                title_en=args["title_en"],
                author_en=args.get("author_en", ""),
                source_path=args.get("source_path", ""),
                source_format=args.get("source_format", "epub"),
                recommended_mode=args.get("recommended_mode", "mode_b"),
                genre=args.get("genre", "default"),
                units=args.get("units"),
            )
        if action == "plan":
            return plan_work(args["book_dir"], wave_size=int(args.get("wave_size", 4)))
        if action == "update_unit":
            fields = {
                k: args[k]
                for k in ("status", "title", "mode", "source_file", "output_file", "notes")
                if k in args and args[k] is not None
            }
            return update_unit_state(args["book_dir"], args["unit_id"], **fields)
        if action == "lock_unit":
            return set_human_lock(args["book_dir"], args["unit_id"], bool(args.get("locked", True)))
        if action == "lock_voice_bible":
            return lock_voice_bible(args["book_dir"], bool(args.get("locked", True)))
        if action == "glossary_impact":
            if args.get("snapshot"):
                return snapshot_glossary_state(args["book_dir"], args.get("glossary_path"))
            return glossary_impact(args["book_dir"], args.get("glossary_path"))
        if action == "bundle":
            return bundle_workspace(args["book_dir"], out_zip=args.get("out_zip"))
        if action == "unbundle":
            return unbundle_workspace(args["zip_path"], dest_dir=args.get("dest_dir"))
        raise ValueError(f"Unknown pyanso_state action: {action!r}")
    if name == "pyanso_extract":
        action = args.get("action", "")
        if action == "cover":
            return extract_epub_cover(args["source_path"], args["out_dir"])
        if action == "session":
            return extract_session_packet(
                args["source_path"],
                chapters=args.get("chapters"),
                title=args.get("title", "Session"),
                voice_bible_path=args.get("voice_bible_path"),
                glossary_path=args.get("glossary_path"),
                source_out=args.get("source_out"),
                packet_out=args.get("packet_out"),
                extract_images_dir=args.get("extract_images_dir"),
            )
        if action == "segments":
            return extract_epub_segments(
                args["source_path"],
                args["out_dir"],
                spine_indices=args.get("spine_indices"),
            )
        raise ValueError(f"Unknown pyanso_extract action: {action!r}")
    if name == "pyanso_check_burmese":
        return check_file(
            args["target_path"],
            source_path=args.get("source_path"),
            glossary_path=args.get("glossary_path"),
            in_place=bool(args.get("in_place", False)),
        )
    if name == "pyanso_publish":
        action = args.get("action", "")
        if action == "splice_epub":
            return splice_epub(
                args["source_epub"],
                args["segments_dir"],
                args["output_epub"],
                title_my=args.get("title_my"),
                toc_translations=args.get("toc_translations"),
                genre=args.get("genre", "default"),
                embed_fonts=bool(args.get("embed_fonts", True)),
                cover_image=args.get("cover_image"),
            )
        if action == "bind_release":
            return bind_release(
                args["config_path"],
                build_pdf=bool(args.get("build_pdf", True)),
                build_epub=bool(args.get("build_epub", True)),
                render_qa=bool(args.get("render_qa", False)),
            )
        raise ValueError(f"Unknown pyanso_publish action: {action!r}")
    raise ValueError(f"Unknown tool: {name}")


def _write_message(msg: dict[str, Any], use_framing: bool = False) -> None:
    raw = json.dumps(msg, ensure_ascii=False)
    if use_framing:
        data = raw.encode("utf-8")
        sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode("ascii"))
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    else:
        sys.stdout.write(raw + "\n")
        sys.stdout.flush()


def _read_message() -> tuple[dict[str, Any] | None, bool]:
    first = sys.stdin.buffer.readline()
    if not first:
        return None, False
    line = first.decode("utf-8", errors="replace").strip()
    if not line:
        return _read_message()
    if line.lower().startswith("content-length:"):
        length = int(line.split(":", 1)[1].strip())
        while True:
            hdr = sys.stdin.buffer.readline()
            if not hdr or hdr in (b"\r\n", b"\n"):
                break
        body = sys.stdin.buffer.read(length)
        return json.loads(body.decode("utf-8")), True
    return json.loads(line), False


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        proto = params.get("protocolVersion", "2024-11-05")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tname = params.get("name", "")
        targs = params.get("arguments") or {}
        try:
            res = _dispatch_tool(tname, targs)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            sys.stderr.write(f"[pyan-so mcp] error in {tname}: {exc}\n{traceback.format_exc()}\n")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc), "tool": tname}, ensure_ascii=False)}],
                    "isError": True,
                },
            }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    while True:
        try:
            req, framed = _read_message()
        except Exception as exc:
            sys.stderr.write(f"[pyan-so mcp] parse error: {exc}\n")
            continue
        if req is None:
            break
        resp = handle_request(req)
        if resp is not None:
            _write_message(resp, use_framing=framed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
