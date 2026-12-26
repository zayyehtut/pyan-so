"""Print-grade Burmese PDF binder for ပြန်ဆို (Pyan So) — Mode B.

Config-driven (`release_config.yaml`), zero hardcoded book metadata:
- Auto-probes WeasyPrint & PIL interpreters so pyenv/venv never fails.
- Pyan So typography: Noto Sans Myanmar Regular body (8.95pt, line-height 1.88,
  text-align: left — NEVER justify), Noto Serif Myanmar Bold display headings,
  `<hr>` hairlines, zero CSS `inset`.
- 2-pass WeasyPrint anchor extraction (`page.anchors`) for exact Myanmar-digit
  2-column HTML `<table>` TOC.
- Original cover image embedded as-is (or minimal typographic Pyan So fallback cover).
- Strict reader sanitizer removing editorial metadata (`အခန်းအနှစ်ချုပ်`, `⏱`, etc.).
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from core.env import find_myanmar_fonts, find_weasyprint_python
from core.epub_builder import PartDoc, SectionItem, build_clean_epub, to_my_num
from core.epub_splicer import GENRE_ACCENTS
from core.yaml_io import loads_yaml

DEFAULT_BANNED_SUBSTRINGS = (
    "အခန်းအနှစ်ချုပ်",
    "ခန့်မှန်းဖတ်ချိန်",
    "⏱",
    "Voice Bible",
    "Glossary",
)


_INLINE_TAG_OR_ENTITY_RE = re.compile(r"(<[^>]+>|&[A-Za-z0-9#]+;)")
_LATIN_RUN_RE = re.compile(r"([A-Za-z][A-Za-z0-9'’./+-]*(?:\s+[A-Za-z0-9'’./+-]+)*)")


def _wrap_inline_latin(rendered_html: str) -> str:
    """Wrap inline Latin runs inside mixed Myanmar prose so PDF can optically scale them (0.89em)."""
    if not re.search(r"[\u1000-\u104F]", rendered_html):
        return rendered_html
    parts = _INLINE_TAG_OR_ENTITY_RE.split(rendered_html)
    out: list[str] = []
    for part in parts:
        if not part or part.startswith("<") or (part.startswith("&") and part.endswith(";")):
            out.append(part)
        else:
            out.append(_LATIN_RUN_RE.sub(r'<span class="latin-inline">\1</span>', part))
    return "".join(out)


def _inline_md_to_html(text: str) -> str:
    esc = html.escape(text, quote=False)
    esc = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", esc)
    esc = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)
    esc = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", esc)
    return _wrap_inline_latin(esc)


def _strip_outer_italics(line: str) -> str:
    s = line.strip()
    if s.startswith("*") and not s.startswith("**") and s.endswith("*") and not s.endswith("**"):
        inner = s[1:-1].strip()
        if "*" not in inner:
            return inner
    return s


def _is_pure_italic_block(line: str) -> bool:
    s = line.strip()
    if not s or re.match(r"^\*\*[^*]+\*\*\s*[—\-:]", s):
        return False
    rendered = _inline_md_to_html(s)
    without = re.sub(r"<strong><em>.*?</em></strong>", "", rendered)
    without = re.sub(r"<em>.*?</em>", "", without)
    return re.sub(r"\s+", "", without) == ""


def _format_block(line: str, mode: str, primary_speakers: set[str]) -> str:
    s = line.strip()
    if mode == "authors_note":
        return f'<p class="essay">{_inline_md_to_html(_strip_outer_italics(s))}</p>'
    if mode == "essay":
        if s.startswith("— ") and len(s) <= 60:
            return f'<p class="signature">{_inline_md_to_html(s)}</p>'
        return f'<p class="essay">{_inline_md_to_html(s)}</p>'

    # Generic bold speaker turn: **Speaker** — text
    m_turn = re.match(r"^\*\*([^*]+)\*\*\s*[—\-:]\s*(.+)$", s)
    if m_turn:
        speaker = m_turn.group(1).strip()
        body = _inline_md_to_html(m_turn.group(2).strip())
        cls = "speaker-primary" if speaker in primary_speakers else "speaker-secondary"
        return (
            '<p class="turn">'
            f'<span class="speaker {cls}">{html.escape(speaker)}</span>'
            '<span class="dash"> — </span>'
            f"{body}</p>"
        )

    if _is_pure_italic_block(s):
        rendered = _inline_md_to_html(s)
        if rendered.startswith("<em>") and rendered.endswith("</em>") and "<strong>" not in rendered:
            return f'<p class="narrator">{rendered[4:-5]}</p>'
        return f'<p class="narrator narrator-mixed">{rendered}</p>'

    return f'<p class="essay">{_inline_md_to_html(s)}</p>'


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def _is_table_separator(line: str) -> bool:
    s = line.strip()
    if "|" not in s:
        return False
    cells = _split_table_row(s)
    return bool(cells) and all(bool(re.fullmatch(r":?-{3,}:?", c)) for c in cells)


def _is_scene_break(line: str) -> bool:
    s = line.strip()
    return bool(re.fullmatch(r"(?:-{3,}|\*{3,}|\*(?:\s+\*){2,})", s))


def parse_markdown_file(
    path: Path,
    sec_counter: list[int],
    *,
    mode: str = "dialogue",
    primary_speakers: set[str] | None = None,
    base_dir: Path | None = None,
) -> tuple[list[str], list[SectionItem]]:
    speakers = primary_speakers or set()
    preamble: list[str] = []
    sections: list[SectionItem] = []
    current_sec: SectionItem | None = None
    lines = path.read_text(encoding="utf-8").splitlines()
    list_buf: list[str] = []
    ol_buf: list[str] = []
    quote_buf: list[str] = []

    def _emit_block(html_blk: str) -> None:
        if current_sec is None:
            preamble.append(html_blk)
        else:
            current_sec.blocks_html.append(html_blk)

    def _flush_list() -> None:
        if list_buf:
            _emit_block('<ul class="md-list">' + "".join(f"<li>{item}</li>" for item in list_buf) + "</ul>")
            list_buf.clear()

    def _flush_ol() -> None:
        if ol_buf:
            _emit_block('<ol class="md-ol">' + "".join(f"<li>{item}</li>" for item in ol_buf) + "</ol>")
            ol_buf.clear()

    def _flush_quote() -> None:
        if quote_buf:
            inner = "".join(f"<p>{ln}</p>" for ln in quote_buf)
            _emit_block(f'<blockquote class="md-quote">{inner}</blockquote>')
            quote_buf.clear()

    def _flush_all() -> None:
        _flush_list()
        _flush_ol()
        _flush_quote()

    idx = 0
    while idx < len(lines):
        line = lines[idx]
        s = line.strip()
        if not s:
            _flush_all()
            idx += 1
            continue
        if s.startswith("### အခန်းအနှစ်ချုပ်"):
            _flush_all()
            break
        if idx == 0 and s.startswith("# "):
            _flush_all()
            idx += 1
            continue
        if s.startswith("⏱"):
            idx += 1
            continue
        if _is_scene_break(s):
            _flush_all()
            _emit_block('<hr class="scene-break"/>')
            idx += 1
            continue
        if s.startswith("## "):
            _flush_all()
            title = s[3:].strip()
            sec_counter[0] += 1
            current_sec = SectionItem(anchor=f"sec-{sec_counter[0]:03d}", title=title)
            sections.append(current_sec)
            idx += 1
            continue
        if s.startswith("### "):
            _flush_all()
            title = s[4:].strip()
            _emit_block(f'<h3 class="sub-heading">{_inline_md_to_html(title)}</h3>')
            idx += 1
            continue
        # GFM pipe table
        if "|" in s and idx + 1 < len(lines) and _is_table_separator(lines[idx + 1]):
            _flush_all()
            headers = _split_table_row(s)
            idx += 2
            body_rows: list[list[str]] = []
            while idx < len(lines):
                rs = lines[idx].strip()
                if not rs or "|" not in rs:
                    break
                body_rows.append(_split_table_row(rs))
                idx += 1
            thead = "<thead><tr>" + "".join(f"<th>{_inline_md_to_html(h)}</th>" for h in headers) + "</tr></thead>"
            tbody_parts = []
            for row in body_rows:
                padded = row + [""] * max(0, len(headers) - len(row))
                tbody_parts.append("<tr>" + "".join(f"<td>{_inline_md_to_html(c)}</td>" for c in padded[:len(headers)]) + "</tr>")
            tbody = f"<tbody>{''.join(tbody_parts)}</tbody>" if tbody_parts else ""
            _emit_block(f'<table class="md-table">{thead}{tbody}</table>')
            continue
        m_img = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", s)
        if m_img:
            _flush_all()
            alt_txt = html.escape(m_img.group(1).strip() or "Diagram")
            raw_img = m_img.group(2).strip()
            img_path = Path(raw_img)
            if not img_path.is_absolute():
                root = base_dir if base_dir is not None else path.parent
                cand = root / raw_img
                img_path = cand if cand.is_file() else (path.parent / raw_img)
            if img_path.is_file():
                abs_str = str(img_path.resolve())
                uri = img_path.resolve().as_uri()
                _emit_block(
                    f'<figure class="diagram"><img src="{html.escape(uri)}" '
                    f'data-epub-src="{html.escape(abs_str)}" alt="{alt_txt}"/></figure>'
                )
            idx += 1
            continue
        if s.startswith(">"):
            _flush_list()
            _flush_ol()
            qtxt = s[1:].strip()
            if qtxt:
                quote_buf.append(_inline_md_to_html(qtxt))
            idx += 1
            continue
        m_li = re.match(r"^[-*]\s+(.+)$", s)
        if m_li:
            _flush_ol()
            _flush_quote()
            list_buf.append(_inline_md_to_html(m_li.group(1).strip()))
            idx += 1
            continue
        m_ol = re.match(r"^\d+\.\s+(.+)$", s)
        if m_ol:
            _flush_list()
            _flush_quote()
            ol_buf.append(_inline_md_to_html(m_ol.group(1).strip()))
            idx += 1
            continue
        _flush_all()
        _emit_block(_format_block(s, mode=mode, primary_speakers=speakers))
        idx += 1

    _flush_all()
    return preamble, sections


def load_parts_from_config(config: dict[str, Any], base_dir: Path) -> list[PartDoc]:
    sec_counter = [0]
    primary_speakers = set(config.get("book", {}).get("primary_speakers", []) or [])
    part_defs = config.get("parts", [])
    parts: list[PartDoc] = []

    if part_defs:
        for idx, pdef in enumerate(part_defs, 1):
            pdoc = PartDoc(
                slug=str(pdef.get("slug") or f"part_{idx:02d}"),
                kind=str(pdef.get("kind") or "chapter"),
                label=str(pdef.get("label") or f"အခန်း ({to_my_num(idx)})"),
                theme=str(pdef.get("theme") or ""),
                motif=str(pdef.get("motif") or ""),
                running_header=str(pdef.get("running_header") or ""),
            )
            mode = str(pdef.get("mode") or ("essay" if pdoc.kind in ("front_essay", "afterword") else "dialogue"))
            for raw_fp in pdef.get("files", []):
                fp = Path(raw_fp)
                if not fp.is_absolute():
                    fp = base_dir / fp
                pre, secs = parse_markdown_file(
                    fp, sec_counter, mode=mode, primary_speakers=primary_speakers, base_dir=base_dir
                )
                if pre:
                    pdoc.preamble_html.extend(pre)
                pdoc.sections.extend(secs)
            if pdoc.sections and not pdoc.label:
                pdoc.label = pdoc.sections[0].title
            if not pdoc.running_header:
                pdoc.running_header = f"{pdoc.label} — {pdoc.theme}" if pdoc.theme else pdoc.label
            parts.append(pdoc)
        return parts

    # Auto-discover translated/*_my.md if parts list is omitted
    trans_dir = base_dir / "translated"
    files = sorted(trans_dir.glob("*_my.md")) if trans_dir.is_dir() else []
    for idx, fp in enumerate(files, 1):
        pre, secs = parse_markdown_file(fp, sec_counter, mode="dialogue", primary_speakers=primary_speakers)
        if not secs and pre:
            secs = [SectionItem(anchor=f"sec-{sec_counter[0] + 1:03d}", title=fp.stem, blocks_html=pre)]
            sec_counter[0] += 1
            pre = []
        label = f"အခန်း ({to_my_num(idx)})"
        parts.append(PartDoc(
            slug=fp.stem,
            kind="chapter",
            label=label,
            theme=secs[0].title if secs else "",
            sections=secs,
            preamble_html=pre,
            running_header=f"{label} — {secs[0].title}" if secs else label,
        ))
    return parts


def audit_clean_release_text(parts: list[PartDoc], banned: tuple[str, ...] = DEFAULT_BANNED_SUBSTRINGS) -> None:
    """Assert zero editorial metadata leaked into reader-edition blocks."""
    for p in parts:
        blobs = list(p.preamble_html) + [p.label, p.theme]
        for s in p.sections:
            blobs.append(s.title)
            blobs.extend(s.blocks_html)
        joined = "\n".join(blobs)
        for token in banned:
            if token and token in joined:
                raise ValueError(f"Release sanitizer caught banned editorial text '{token}' in part '{p.slug}'")


def _run_weasyprint_render(html_path: Path, write_pdf: Path | None = None) -> tuple[dict[str, int], int]:
    wp_py, _ = find_weasyprint_python()
    if wp_py:
        script = (
            "import json, sys, weasyprint\n"
            "doc = weasyprint.HTML(sys.argv[1]).render()\n"
            "if len(sys.argv) > 2 and sys.argv[2]:\n"
            "    doc.write_pdf(sys.argv[2])\n"
            "amap = {}\n"
            "for idx, p in enumerate(doc.pages, 1):\n"
            "    for aid in p.anchors.keys():\n"
            "        amap.setdefault(aid, idx)\n"
            "print(json.dumps({'total': len(doc.pages), 'anchors': amap}))\n"
        )
        out = subprocess.check_output(
            [wp_py, "-c", script, str(html_path), str(write_pdf or "")],
            text=True,
        )
        data = json.loads(out.strip().splitlines()[-1])
        return data["anchors"], int(data["total"])

    wp_cli = shutil.which("weasyprint")
    if wp_cli and write_pdf:
        subprocess.check_call([wp_cli, str(html_path), str(write_pdf)])
        return {}, 0
    raise RuntimeError(
        "WeasyPrint is not installed in any detected Python interpreter. "
        "Run `pyan-so doctor` for installation hints."
    )


def _cover_html(config: dict[str, Any]) -> str:
    """Render minimal typographic Pyan So framed cover for coverless books."""
    book_meta = config.get("book", {})
    theme = config.get("theme", {})
    cover_cfg = config.get("cover", {}) or {}
    title_my = html.escape(str(book_meta.get("title_my") or book_meta.get("title_en") or "Untitled"))
    subtitle_my = html.escape(str(book_meta.get("subtitle_my", "")))
    author_my = html.escape(str(book_meta.get("author_my") or book_meta.get("author_en") or ""))
    author_en = html.escape(str(book_meta.get("author_en", "")).upper())
    kicker_my = html.escape(str(book_meta.get("kicker_my", "ဒစ်ဂျစ်တယ် ဘာသာပြန်စာအုပ်")))

    paper_hex = "#FFFFFF" if str(theme.get("paper", "cream")).lower() == "white" else "#F9F6F0"
    accent_key = str(theme.get("accent") or book_meta.get("genre") or "default").lower()
    accent_hex = accent_key if accent_key.startswith("#") else GENRE_ACCENTS.get(accent_key, GENRE_ACCENTS["default"])
    page_size = str(theme.get("page_size", "5.5in 8.5in"))
    w_str, h_str = (page_size.split() + ["8.5in"])[:2]

    show_imprint = bool(cover_cfg.get("show_imprint", True))
    imprint_block = (
        '<div class="imprint"><div class="imprint-my">ပြန်ဆို</div><div class="imprint-en">PYAN SO</div></div>'
        if show_imprint
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="my"><head><meta charset="utf-8"/><style>
@page {{ size: {w_str} {h_str}; margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 0.42in; width: {w_str}; height: {h_str}; background: {paper_hex}; color: #1E1E1E; }}
.frame-outer {{
  width: 100%; height: 100%;
  border: 1.4pt solid {accent_hex};
  padding: 6pt;
}}
.frame-inner {{
  width: 100%; height: 100%;
  border: 0.5pt solid {accent_hex};
  text-align: center;
  padding: 1.15in 0.4in 0.6in 0.4in;
}}
.kicker {{ font-family: "Noto Sans Myanmar", sans-serif; font-size: 7.6pt; font-weight: 700; color: {accent_hex}; margin-bottom: 22pt; }}
.title {{ font-family: "Noto Serif Myanmar", serif; font-size: 24pt; font-weight: 700; color: #1E1E1E; line-height: 1.56; margin-bottom: 14pt; }}
.subtitle {{ font-family: "Noto Sans Myanmar", sans-serif; font-size: 9pt; color: #4A4640; line-height: 1.85; max-width: 3.1in; margin: 0 auto 24pt auto; }}
.rule {{ width: 22mm; height: 0; border: 0; border-top: 1.2pt solid {accent_hex}; margin: 0 auto 24pt auto; }}
.author {{ font-family: "Noto Sans Myanmar", sans-serif; font-size: 11pt; font-weight: 700; color: #1E1E1E; margin-bottom: 4pt; }}
.author-en {{ font-family: "Liberation Serif", Georgia, serif; font-size: 7.2pt; letter-spacing: 0.16em; color: #6E6A63; }}
.imprint {{ margin-top: 1.95in; }}
.imprint-my {{ font-family: "Noto Serif Myanmar", serif; font-size: 11.5pt; font-weight: 700; color: {accent_hex}; }}
.imprint-en {{ font-family: "Liberation Serif", Georgia, serif; font-size: 6.2pt; letter-spacing: 0.22em; color: #6E6A63; margin-top: 2pt; }}
</style></head><body>
<div class="frame-outer"><div class="frame-inner">
  <div class="kicker">{kicker_my}</div>
  <div class="title">{title_my}</div>
  {f'<div class="subtitle">{subtitle_my}</div>' if subtitle_my else ''}
  <hr class="rule"/>
  {f'<div class="author">{author_my}</div>' if author_my else ''}
  {f'<div class="author-en">{author_en}</div>' if author_en else ''}
  {imprint_block}
</div></div>
</body></html>"""


def render_cover_image(config: dict[str, Any], base_dir: Path, out_dir: Path) -> Path | None:
    """Return the original cover image as-is, or render a minimal typographic cover if none is set."""
    cover_cfg = config.get("cover", {}) or {}
    raw_img = str(cover_cfg.get("image") or cover_cfg.get("background_image") or "").strip()
    if raw_img:
        img_path = Path(raw_img) if Path(raw_img).is_absolute() else (base_dir / raw_img)
        if img_path.is_file():
            return img_path.resolve()

    cover_html = out_dir / "_pyanso_cover.html"
    cover_pdf = out_dir / "_pyanso_cover.pdf"
    cover_html.write_text(_cover_html(config), encoding="utf-8")
    _run_weasyprint_render(cover_html, write_pdf=cover_pdf)

    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return None
    prefix = out_dir / "_pyanso_cover_img"
    subprocess.check_call([pdftoppm, "-png", "-r", "220", "-f", "1", "-l", "1", "-singlefile", str(cover_pdf), str(prefix)])
    cover_png = out_dir / "_pyanso_cover_img.png"
    return cover_png if cover_png.is_file() else None


def _compose_book_html(
    parts: list[PartDoc],
    config: dict[str, Any],
    page_map: dict[str, str],
    cover_img: Path | None,
) -> str:
    book_meta = config.get("book", {})
    theme = config.get("theme", {})
    title_my = html.escape(str(book_meta.get("title_my") or book_meta.get("title_en") or "Untitled"))
    subtitle_my = html.escape(str(book_meta.get("subtitle_my", "")))
    title_en = html.escape(str(book_meta.get("title_en", "")))
    author_my = html.escape(str(book_meta.get("author_my") or book_meta.get("author_en") or ""))
    author_en = html.escape(str(book_meta.get("author_en", "")).upper())
    kicker_my = html.escape(str(book_meta.get("kicker_my", "ဒစ်ဂျစ်တယ် ဘာသာပြန်စာအုပ်")))
    edition_label = html.escape(str(book_meta.get("edition_label_my", "မြန်မာဘာသာပြန်")))
    original_year = html.escape(str(book_meta.get("original_year_my", "")))
    imprint_colophon = bool(theme.get("imprint_colophon", True))

    paper_hex = "#FFFFFF" if str(theme.get("paper", "cream")).lower() == "white" else "#F9F6F0"
    accent_key = str(theme.get("accent") or book_meta.get("genre") or "default").lower()
    accent_hex = accent_key if accent_key.startswith("#") else GENRE_ACCENTS.get(accent_key, GENRE_ACCENTS["default"])
    page_size = str(theme.get("page_size", "5.5in 8.5in"))
    w_str, h_str = (page_size.split() + ["8.5in"])[:2]

    # Build 2-column HTML <table> TOC rows
    toc_rows: list[str] = []
    for p in parts:
        if p.kind in ("front_essay", "intro") and len(p.sections) == 1:
            sec = p.sections[0]
            pno = page_map.get(sec.anchor, "၁")
            toc_rows.append(
                '<tr class="toc-row toc-part">'
                f'<td class="toc-td-title"><a href="#{html.escape(sec.anchor)}">{html.escape(sec.title)}</a></td>'
                f'<td class="toc-td-page"><a href="#{html.escape(sec.anchor)}">{pno}</a></td>'
                "</tr>"
            )
        else:
            first_anchor = p.sections[0].anchor if p.sections else p.slug
            pno = page_map.get(first_anchor, "၁")
            label = f"{p.label} — {p.theme}" if p.theme else p.label
            toc_rows.append(
                '<tr class="toc-row toc-part">'
                f'<td class="toc-td-title"><a href="#{html.escape(first_anchor)}">{html.escape(label)}</a></td>'
                f'<td class="toc-td-page"><a href="#{html.escape(first_anchor)}">{pno}</a></td>'
                "</tr>"
            )
            for sec in p.sections:
                spno = page_map.get(sec.anchor, "၁")
                toc_rows.append(
                    '<tr class="toc-row toc-sub">'
                    f'<td class="toc-td-title"><a href="#{html.escape(sec.anchor)}">{html.escape(sec.title)}</a></td>'
                    f'<td class="toc-td-page"><a href="#{html.escape(sec.anchor)}">{spno}</a></td>'
                    "</tr>"
                )

    cover_html = ""
    if cover_img and cover_img.is_file():
        cover_html = f'<section class="cover-page"><img src="{cover_img.as_uri()}" alt="{title_my}"/></section>'

    colophon_html = ""
    if imprint_colophon:
        colophon_html = (
            '<hr class="cr-rule"/>'
            '<div class="cr-brand">ပြန်ဆို</div>'
            '<div class="cr-brand-en">PYAN SO</div>'
            '<div>ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်</div>'
        )

    body_sections: list[str] = []
    for p in parts:
        hdr = html.escape(p.running_header or p.label)
        if p.kind in ("front_essay", "intro") and len(p.sections) == 1:
            sec = p.sections[0]
            body_sections.append(
                '<section class="body-flow">'
                f'<div class="running-marker">{hdr}</div>'
                f'<h1 id="{html.escape(sec.anchor)}" class="major-heading">{html.escape(sec.title)}</h1>'
                + "\n".join(sec.blocks_html)
                + "</section>"
            )
        elif p.kind == "afterword":
            inner = [f'<div class="running-marker">{hdr}</div>']
            inner.append(f'<h1 id="{html.escape(p.slug)}" class="major-heading">{html.escape(p.label)}</h1>')
            inner.extend(p.preamble_html)
            for sec in p.sections:
                inner.append(f'<h2 id="{html.escape(sec.anchor)}" class="section-heading">{html.escape(sec.title)}</h2>')
                inner.extend(sec.blocks_html)
            body_sections.append('<section class="body-flow afterword-body">' + "\n".join(inner) + "</section>")
        else:
            motif_html = f'<div class="part-motif">{html.escape(p.motif)}</div>' if p.motif else ""
            theme_html = f'<div class="part-theme">{html.escape(p.theme)}</div>' if p.theme else ""
            body_sections.append(
                '<section class="part-opener">'
                f'<div class="running-marker">{hdr}</div>'
                f"{motif_html}"
                f'<div class="part-title">{html.escape(p.label)}</div>'
                '<hr class="part-rule"/>'
                f"{theme_html}"
                "</section>"
            )
            inner = [f'<div class="running-marker">{hdr}</div>']
            inner.extend(p.preamble_html)
            for sec in p.sections:
                inner.append(f'<h2 id="{html.escape(sec.anchor)}" class="section-heading">{html.escape(sec.title)}</h2>')
                inner.extend(sec.blocks_html)
            body_sections.append('<section class="body-flow">' + "\n".join(inner) + "</section>")

    return f"""<!DOCTYPE html>
<html lang="my"><head><meta charset="utf-8"/><style>
  @counter-style myanmar-num {{
    system: numeric;
    symbols: "၀" "၁" "၂" "၃" "၄" "၅" "၆" "၇" "၈" "၉";
  }}
  @page {{
    size: {w_str} {h_str};
    margin: 20mm 17mm 19mm 17mm;
    background: {paper_hex};
  }}
  @page cover {{
    margin: 0;
    @top-center {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}
  @page frontmatter {{
    margin: 20mm 18mm 18mm 18mm;
    background: {paper_hex};
    @top-center {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}
  @page toc_page {{
    margin: 18mm 15mm 16mm 15mm;
    background: {paper_hex};
    @top-center {{
      content: "မာတိကာ";
      font-family: "Noto Sans Myanmar", sans-serif;
      font-size: 7.5pt; font-weight: 700; color: #6E6A63;
      border-bottom: 0.4pt solid #DDD7CE; width: 100%;
      padding-bottom: 3pt; margin-bottom: 4pt; vertical-align: bottom;
    }}
    @bottom-center {{ content: none; }}
  }}
  @page part_opener {{
    counter-increment: bookpage;
    margin: 22mm 20mm 20mm 20mm;
    background: {paper_hex};
    @top-center {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}
  @page body_page {{
    counter-increment: bookpage;
    margin: 20mm 17mm 19mm 17mm;
    background: {paper_hex};
    @top-center {{
      content: string(running-part);
      font-family: "Noto Sans Myanmar", sans-serif;
      font-size: 7pt; color: #6E6A63;
      border-bottom: 0.4pt solid #DDD7CE; width: 100%;
      padding-bottom: 3.5pt; margin-bottom: 6pt; vertical-align: bottom;
    }}
    @bottom-center {{
      content: counter(bookpage, myanmar-num);
      font-family: "Noto Sans Myanmar", sans-serif;
      font-size: 8.2pt; color: #57534E;
      vertical-align: top; padding-top: 4pt;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 0; counter-reset: bookpage 0;
    background: {paper_hex}; color: #1E1E1E;
    font-family: "Noto Sans Myanmar", "Liberation Serif", sans-serif;
    font-size: 8.95pt; line-height: 1.9; text-align: left;
  }}
  .latin-inline {{ font-size: 0.89em; }}
  .running-marker {{ string-set: running-part content(); height: 0; overflow: hidden; font-size: 0; }}
  .cover-page {{ page: cover; width: {w_str}; height: {h_str}; break-after: page; overflow: hidden; }}
  .cover-page img {{ width: {w_str}; height: {h_str}; display: block; object-fit: cover; }}
  .half-title {{ page: frontmatter; break-after: page; padding-top: 2.55in; text-align: center; }}
  .half-title-text {{ font-family: "Noto Serif Myanmar", serif; font-size: 16.5pt; font-weight: 700; color: #1E1E1E; }}
  .half-title-dot {{ width: 12mm; height: 0; border: 0; border-top: 0.8pt solid {accent_hex}; margin: 12pt auto 0 auto; }}
  .title-page {{ page: frontmatter; break-after: page; text-align: center; padding-top: 1.05in; }}
  .tp-kicker {{ font-size: 7.8pt; color: {accent_hex}; font-weight: 700; margin-bottom: 14pt; }}
  .tp-title {{ font-family: "Noto Serif Myanmar", serif; font-size: 22pt; font-weight: 700; line-height: 1.56; margin-bottom: 10pt; }}
  .tp-subtitle {{ font-size: 8.8pt; line-height: 1.85; color: #4A4640; max-width: 3.1in; margin: 0 auto 18pt auto; }}
  .tp-rule {{ width: 24mm; height: 0; border: 0; border-top: 1pt solid {accent_hex}; margin: 0 auto 18pt auto; }}
  .tp-authors {{ font-size: 10.6pt; font-weight: 700; margin-bottom: 5pt; }}
  .tp-authors-en {{ font-family: "Liberation Serif", Georgia, serif; font-size: 7.2pt; letter-spacing: 0.14em; color: #6E6A63; }}
  .tp-bottom {{ border-top: 0.5pt solid #D6D3D1; padding-top: 8pt; width: 2.3in; margin: 1.55in auto 0 auto; }}
  .tp-edition {{ font-size: 8.5pt; font-weight: 700; color: #57534E; }}
  .copyright-page {{ page: frontmatter; break-after: page; padding-top: 3.55in; font-size: 7.6pt; line-height: 1.9; color: #57534E; }}
  .cr-title {{ font-family: "Noto Serif Myanmar", serif; font-size: 10.2pt; font-weight: 700; color: #1E1E1E; margin-bottom: 4pt; }}
  .cr-rule {{ width: 18mm; height: 0; border: 0; border-top: 0.6pt solid #CFC9BE; margin: 9pt 0; }}
  .cr-brand {{ font-family: "Noto Serif Myanmar", serif; font-size: 10pt; font-weight: 700; color: {accent_hex}; }}
  .cr-brand-en {{ font-family: "Liberation Serif", Georgia, serif; font-size: 6pt; letter-spacing: 0.2em; color: #6E6A63; margin-bottom: 2pt; }}
  .toc-section {{ page: toc_page; break-after: page; }}
  .toc-heading {{ font-family: "Noto Serif Myanmar", serif; font-size: 14pt; font-weight: 700; text-align: center; margin: 0 0 10pt 0; }}
  .toc-table {{ width: 100%; border-collapse: collapse; margin: 0; }}
  .toc-row td {{ vertical-align: bottom; padding: 1.8pt 0; border-bottom: 0.45pt dotted #D6D3D1; }}
  .toc-row a {{ text-decoration: none; color: inherit; display: block; }}
  .toc-td-title {{ padding-right: 8pt; }}
  .toc-td-page {{ width: 32pt; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
  .toc-part td {{ font-weight: 700; color: {accent_hex}; padding-top: 6pt; font-size: 8.6pt; }}
  .toc-sub .toc-td-title {{ padding-left: 12pt; font-size: 8.2pt; color: #2F2B27; }}
  .toc-sub .toc-td-page {{ font-size: 8pt; color: #57534E; }}
  .part-opener {{ page: part_opener; break-after: page; padding-top: 2.05in; text-align: right; }}
  .part-motif {{ font-size: 40pt; color: #B8B2A8; line-height: 1.1; margin-bottom: 14pt; }}
  .part-title {{ font-family: "Noto Serif Myanmar", serif; font-size: 20pt; font-weight: 700; color: #1E1E1E; }}
  .part-rule {{ width: 28mm; height: 0; border: 0; border-top: 1.2pt solid {accent_hex}; margin: 10pt 0 12pt auto; }}
  .part-theme {{ font-size: 10.5pt; color: #4A4640; }}
  .body-flow {{ page: body_page; break-after: page; }}
  .body-flow:last-of-type {{ break-after: auto; }}
  h1.major-heading {{ font-family: "Noto Serif Myanmar", serif; font-size: 14pt; font-weight: 700; color: #1E1E1E; border-bottom: 1.2pt solid {accent_hex}; padding-bottom: 5pt; margin: 0 0 12pt 0; break-after: avoid; }}
  h2.section-heading {{ font-family: "Noto Serif Myanmar", serif; font-size: 10.6pt; font-weight: 700; color: #1E1E1E; border-left: 2.6pt solid {accent_hex}; padding-left: 7pt; margin: 14pt 0 7pt 0; break-after: avoid; }}
  h3.sub-heading {{ font-size: 9.4pt; font-weight: 700; color: {accent_hex}; margin: 10pt 0 4pt 0; break-after: avoid; }}
  p {{ margin: 0 0 6.5pt 0; orphans: 2; widows: 2; }}
  p.turn {{ margin: 0 0 6.2pt 0; }}
  .speaker {{ font-weight: 700; font-size: 8.6pt; }}
  .speaker-primary {{ color: {accent_hex}; }}
  .speaker-secondary {{ color: #1E293B; }}
  .dash {{ color: #A8A29E; }}
  p.narrator {{ font-style: italic; color: #45403B; border-left: 1.8pt solid #C8BEB4; padding-left: 8pt; margin: 8pt 0; }}
  p.narrator-mixed {{ font-style: normal; }}
  p.essay {{ margin: 0 0 7.2pt 0; }}
  p.signature {{ text-align: right; font-style: italic; font-weight: 700; color: #4A4640; margin: 10pt 0 16pt 0; }}
  figure.diagram {{ text-align: center; margin: 10pt auto; padding: 0; page-break-inside: avoid; break-inside: avoid; }}
  figure.diagram img {{ max-width: 86%; max-height: 4.8in; height: auto; display: inline-block; }}
  ul.md-list, ol.md-ol {{ margin: 4pt 0 9pt 16pt; padding: 0; }}
  ul.md-list li, ol.md-ol li {{ margin: 0 0 4.5pt 0; }}
  blockquote.md-quote {{ margin: 9pt 6pt 9pt 8pt; padding: 3pt 0 3pt 10pt; border-left: 2pt solid {accent_hex}; color: #45403B; font-style: italic; }}
  blockquote.md-quote p {{ margin: 0 0 4pt 0; }}
  blockquote.md-quote p:last-child {{ margin-bottom: 0; }}
  hr.scene-break {{ width: 16mm; height: 0; border: 0; border-top: 0.75pt solid #B8B2A8; margin: 12pt auto; }}
  table.md-table {{ width: 100%; border-collapse: collapse; margin: 9pt 0; font-size: 8.2pt; page-break-inside: avoid; break-inside: avoid; }}
  table.md-table th, table.md-table td {{ border: 0.5pt solid #CFC9BE; padding: 4pt 6pt; text-align: left; vertical-align: top; }}
  table.md-table th {{ background-color: #EFEAE1; font-weight: 700; color: #1E1E1E; }}
  .afterword-body p.essay {{ margin-bottom: 6pt; line-height: 1.82; }}
</style></head><body>
{cover_html}
<section class="half-title">
  <div class="half-title-text">{title_my}</div>
  <hr class="half-title-dot"/>
</section>
<section class="title-page">
  <div class="tp-kicker">{kicker_my}</div>
  <div class="tp-title">{title_my}</div>
  {f'<div class="tp-subtitle">{subtitle_my}</div>' if subtitle_my else ''}
  <hr class="tp-rule"/>
  {f'<div class="tp-authors">{author_my}</div>' if author_my else ''}
  {f'<div class="tp-authors-en">{author_en}</div>' if author_en else ''}
  <div class="tp-bottom"><div class="tp-edition">{edition_label}</div></div>
</section>
<section class="copyright-page">
  <div class="cr-title">{title_my}</div>
  {f'<div>{subtitle_my}</div>' if subtitle_my else ''}
  <hr class="cr-rule"/>
  {f'<div>မူရင်းစာအုပ် — <em>{title_en}</em></div>' if title_en else ''}
  {f'<div>မူရင်းစာရေးဆရာ — {author_en}</div>' if author_en else ''}
  {f'<div>မူရင်းထုတ်ဝေနှစ် — {original_year}</div>' if original_year else ''}
  <hr class="cr-rule"/>
  <div>ဤမြန်မာဘာသာပြန် စာအုပ်သည် ကိုယ်ပိုင်လေ့လာဖတ်ရှုရန် စီစဉ်ထားသော မူဖြစ်ပါသည်။ မူပိုင်ခွင့်အားလုံးသည် မူရင်းစာရေးဆရာများနှင့် ထုတ်ဝေသူများထံတွင် တည်ရှိပါသည်။</div>
  {colophon_html}
</section>
<section class="toc-section">
  <div class="toc-heading">မာတိကာ</div>
  <table class="toc-table">{"".join(toc_rows)}</table>
</section>
{"".join(body_sections)}
</body></html>"""


def render_qa_pngs(pdf_path: Path, out_dir: Path, total_pages: int) -> list[str]:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return []
    qa_dir = out_dir / "qa_pages"
    qa_dir.mkdir(parents=True, exist_ok=True)
    # Sample cover, frontmatter, TOC, opener, early body, final page
    targets = sorted({p for p in (1, 2, 3, 4, 5, 6, 7, total_pages) if 1 <= p <= max(1, total_pages)})
    rendered: list[str] = []
    for pno in targets:
        pref = qa_dir / f"page_{pno:03d}"
        subprocess.check_call([pdftoppm, "-png", "-r", "140", "-f", str(pno), "-l", str(pno), "-singlefile", str(pdf_path), str(pref)])
        fp = qa_dir / f"page_{pno:03d}.png"
        if fp.is_file():
            rendered.append(str(fp))
    return rendered


def bind_release(
    config_path: str | Path,
    *,
    build_pdf: bool = True,
    build_epub: bool = True,
    render_qa: bool = False,
) -> dict[str, Any]:
    """Compile Mode B Print-Grade Pyan So PDF (2-pass TOC) and/or Clean Reflowable EPUB 3."""
    cfg_path = Path(config_path).resolve()
    base_dir = cfg_path.parent
    config = loads_yaml(cfg_path.read_text(encoding="utf-8")) or {}

    release_dir = base_dir / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    book_meta = config.get("book", {}) or {}
    raw_slug = str(book_meta.get("output_stem") or book_meta.get("title_en") or base_dir.name)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", raw_slug).strip("_") or "book"
    if not stem.endswith("(Burmese_Edition)"):
        stem = f"{stem}_(Burmese_Edition)"

    parts = load_parts_from_config(config, base_dir)
    if not parts:
        raise ValueError("No translated sections found. Specify `parts:` in release_config.yaml or populate `translated/*_my.md`.")

    banned = tuple(config.get("exclude_from_release") or DEFAULT_BANNED_SUBSTRINGS)
    audit_clean_release_text(parts, banned=banned)

    cover_png = render_cover_image(config, base_dir, release_dir) if (build_pdf or build_epub) else None
    persistent_cover: Path | None = None
    if cover_png and cover_png.is_file():
        cov_ext = cover_png.suffix.lower() or ".png"
        if cov_ext not in (".png", ".jpg", ".jpeg", ".webp"):
            cov_ext = ".png"
        persistent_cover = release_dir / f"{stem}_cover{cov_ext}"
        if cover_png.resolve() != persistent_cover.resolve():
            shutil.copyfile(cover_png, persistent_cover)

    result: dict[str, Any] = {
        "config": str(cfg_path),
        "parts_count": len(parts),
        "fonts_found": list(find_myanmar_fonts().keys()),
        "cover_image": str(persistent_cover) if persistent_cover else None,
        "cover_png": str(persistent_cover) if persistent_cover else None,
        "pdf": None,
        "epub": None,
        "qa_pngs": [],
    }

    if build_pdf:
        pdf_out = release_dir / f"{stem}.pdf"
        html_path = release_dir / "_pyanso_book.html"
        first_anchor = next((p.sections[0].anchor for p in parts if p.sections), "")

        # Pass 1: measure anchors
        html_path.write_text(_compose_book_html(parts, config, {}, persistent_cover or cover_png), encoding="utf-8")
        anchors_p1, total_p1 = _run_weasyprint_render(html_path, write_pdf=None)
        if first_anchor and first_anchor in anchors_p1:
            first_phys = anchors_p1[first_anchor]
            page_map = {aid: to_my_num(max(1, phys - first_phys + 1)) for aid, phys in anchors_p1.items()}
        else:
            page_map = {}

        # Pass 2: render final PDF with exact Myanmar-digit TOC
        html_path.write_text(_compose_book_html(parts, config, page_map, persistent_cover or cover_png), encoding="utf-8")
        anchors_p2, total_p2 = _run_weasyprint_render(html_path, write_pdf=pdf_out)
        if anchors_p1 and anchors_p2 and anchors_p2 != anchors_p1:
            # One stabilization pass if Myanmar digit widths shifted a TOC line
            first_phys = anchors_p2.get(first_anchor, 1)
            page_map = {aid: to_my_num(max(1, phys - first_phys + 1)) for aid, phys in anchors_p2.items()}
            html_path.write_text(_compose_book_html(parts, config, page_map, persistent_cover or cover_png), encoding="utf-8")
            _, total_p2 = _run_weasyprint_render(html_path, write_pdf=pdf_out)

        result["pdf"] = {
            "path": str(pdf_out),
            "pages": total_p2 or total_p1,
            "bytes": pdf_out.stat().st_size,
            "toc_verified": bool(not anchors_p1 or anchors_p2 == anchors_p1),
        }
        if render_qa:
            result["qa_pngs"] = render_qa_pngs(pdf_out, release_dir, total_p2 or total_p1)

    if build_epub:
        epub_out = release_dir / f"{stem}.epub"
        result["epub"] = build_clean_epub(parts, config, epub_out, cover_image_path=persistent_cover or cover_png)

    # Clean up temporary build files
    for tmp in (
        release_dir / "_pyanso_cover.html",
        release_dir / "_pyanso_cover.pdf",
        release_dir / "_pyanso_cover_img.png",
        release_dir / "_pyanso_book.html",
    ):
        if tmp.exists():
            tmp.unlink()

    return result
