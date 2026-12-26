"""Clean reflowable EPUB 3 compiler for ပြန်ဆို (Pyan So) — Mode B.

100% Python 3.10+ stdlib:
- Escapes all interpolated metadata & text with `html.escape()`.
- Embeds discovered Myanmar Unicode fonts (`NotoSansMyanmar`, `NotoSerifMyanmar`).
- Includes Pyan So Light (#F9F6F0 / #1E1E1E) + Dark (#161618 / #E5E2DC) CSS.
- Validates container order, XML well-formedness, and internal links via
  `core.epub_splicer.validate_epub_archive()`.
"""

from __future__ import annotations

import html
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.env import find_myanmar_fonts
from core.epub_splicer import GENRE_ACCENTS, validate_epub_archive

MY_DIGITS = str.maketrans("0123456789", "၀၁၂၃၄၅၆၇၈၉")


def to_my_num(n: int) -> str:
    return str(n).translate(MY_DIGITS)


@dataclass
class SectionItem:
    anchor: str
    title: str
    blocks_html: list[str] = field(default_factory=list)


@dataclass
class PartDoc:
    slug: str
    kind: str = "chapter"  # "front_essay" | "intro" | "chapter" | "afterword"
    label: str = ""
    theme: str = ""
    motif: str = ""  # optional calligraphic motif (e.g., "勇気")
    sections: list[SectionItem] = field(default_factory=list)
    preamble_html: list[str] = field(default_factory=list)
    running_header: str = ""


def _build_epub_css(paper_hex: str, accent_hex: str, fonts_present: list[str]) -> str:
    faces: list[str] = []
    if "NotoSerifMyanmar-Regular.ttf" in fonts_present:
        faces.append(
            '@font-face { font-family: "NotoSerifMyanmar"; '
            'src: url("../fonts/NotoSerifMyanmar-Regular.ttf") format("truetype"); '
            'font-weight: 400; font-style: normal; }'
        )
    if "NotoSerifMyanmar-Bold.ttf" in fonts_present:
        faces.append(
            '@font-face { font-family: "NotoSerifMyanmar"; '
            'src: url("../fonts/NotoSerifMyanmar-Bold.ttf") format("truetype"); '
            'font-weight: 700; font-style: normal; }'
        )
    if "NotoSansMyanmar-Regular.ttf" in fonts_present:
        faces.append(
            '@font-face { font-family: "NotoSansMyanmar"; '
            'src: url("../fonts/NotoSansMyanmar-Regular.ttf") format("truetype"); '
            'font-weight: 400; font-style: normal; }'
        )
    if "NotoSansMyanmar-Bold.ttf" in fonts_present:
        faces.append(
            '@font-face { font-family: "NotoSansMyanmar"; '
            'src: url("../fonts/NotoSansMyanmar-Bold.ttf") format("truetype"); '
            'font-weight: 700; font-style: normal; }'
        )
    face_css = "\n".join(faces)
    return f"""{face_css}
@font-face {{
  font-family: "PyanSoLatin";
  src: local("Georgia"), local("Liberation Serif"), local("Times New Roman"), local("Helvetica Neue"), local("Arial");
  unicode-range: U+0030-0039, U+0041-005A, U+0061-007A;
  size-adjust: 88%;
}}

body {{
  font-family: "PyanSoLatin", "NotoSansMyanmar", "Noto Sans Myanmar", sans-serif;
  line-height: 1.88;
  color: #1E1E1E;
  background-color: {paper_hex};
  margin: 0.7em 1em;
  text-align: left;
}}
.cover-body {{ margin: 0; padding: 0; text-align: center; background-color: {paper_hex}; }}
.cover-img {{ max-width: 100%; max-height: 100%; height: auto; }}
.center-page {{ text-align: center; margin-top: 16%; }}
.tp-kicker {{ font-size: 0.82em; font-weight: 700; color: {accent_hex}; margin-bottom: 1em; }}
.tp-title {{ font-family: "NotoSerifMyanmar", serif; font-size: 1.85em; font-weight: 700; line-height: 1.52; margin: 0.3em 0; }}
.tp-subtitle {{ font-size: 0.92em; color: #4A4640; margin: 0.8em auto 1.4em auto; max-width: 24em; line-height: 1.8; }}
.tp-rule {{ width: 4em; height: 0; border: 0; border-top: 1px solid {accent_hex}; margin: 1.2em auto; }}
.tp-authors {{ font-weight: 700; margin-top: 1em; }}
.tp-authors-en {{ font-family: Georgia, serif; font-size: 0.78em; letter-spacing: 0.14em; color: #6E6A63; margin-top: 0.3em; }}
.copyright-box {{ margin-top: 32%; font-size: 0.82em; line-height: 1.9; color: #57534E; }}
.colophon-brand {{ margin-top: 1.6em; padding-top: 0.8em; border-top: 0.5px solid #D6D3D1; }}
.colophon-my {{ font-family: "NotoSerifMyanmar", serif; font-size: 1.15em; font-weight: 700; color: {accent_hex}; }}
.colophon-en {{ font-family: Georgia, serif; font-size: 0.72em; letter-spacing: 0.18em; color: #6E6A63; }}
.part-header {{ text-align: right; margin: 18% 0.5em 14% 0; page-break-after: always; }}
.part-motif {{ font-size: 3.1em; color: #A8A29E; line-height: 1.15; margin-bottom: 0.45em; }}
.part-title {{ font-family: "NotoSerifMyanmar", serif; font-size: 1.8em; font-weight: 700; color: #1E1E1E; margin: 0.2em 0; }}
.part-rule {{ width: 5em; height: 0; border: 0; border-top: 1.5px solid {accent_hex}; margin: 0.6em 0 0.7em auto; }}
.part-theme {{ font-style: italic; color: #4A4640; font-size: 1.05em; }}
h1.major-heading {{ font-family: "NotoSerifMyanmar", serif; font-size: 1.48em; font-weight: 700; color: #1E1E1E; margin: 1em 0 0.5em 0; border-bottom: 1.5px solid {accent_hex}; padding-bottom: 0.3em; }}
h2.section-heading {{ font-family: "NotoSerifMyanmar", serif; font-size: 1.12em; font-weight: 700; color: #1E1E1E; margin: 1.6em 0 0.7em 0; padding-left: 0.55em; border-left: 3px solid {accent_hex}; }}
p.turn {{ margin: 0 0 0.78em 0; }}
.speaker {{ font-weight: 700; font-size: 0.94em; }}
.speaker-primary {{ color: {accent_hex}; }}
.speaker-secondary {{ color: #1E293B; }}
.dash {{ color: #A8A29E; }}
p.narrator {{ font-style: italic; color: #45403B; border-left: 2px solid #C8BEB4; padding-left: 0.85em; margin: 1.1em 0; }}
p.narrator-mixed {{ font-style: normal; }}
p.essay {{ margin: 0 0 0.92em 0; }}
p.signature {{ text-align: right; font-style: italic; font-weight: 700; margin: 1.2em 0 2em 0; color: #4A4640; }}
figure.diagram {{ text-align: center; margin: 1.1em auto; padding: 0; page-break-inside: avoid; }}
figure.diagram img {{ max-width: 92%; height: auto; display: inline-block; }}
ul.md-list, ol.md-ol {{ margin: 0.45em 0 1em 1.45em; padding: 0; }}
ul.md-list li, ol.md-ol li {{ margin: 0 0 0.45em 0; }}
blockquote.md-quote {{ margin: 1em 0.6em; padding: 0.35em 0 0.35em 0.9em; border-left: 2.5px solid {accent_hex}; color: #45403B; font-style: italic; }}
blockquote.md-quote p {{ margin: 0 0 0.45em 0; }}
blockquote.md-quote p:last-child {{ margin-bottom: 0; }}
hr.scene-break {{ width: 3.5em; height: 0; border: 0; border-top: 1px solid #C8BEB4; margin: 1.4em auto; }}
table.md-table {{ width: 100%; border-collapse: collapse; margin: 1em 0; font-size: 0.92em; page-break-inside: avoid; }}
table.md-table th, table.md-table td {{ border: 1px solid #D6D3D1; padding: 0.45em 0.6em; text-align: left; vertical-align: top; }}
table.md-table th {{ background-color: #EFEAE1; font-weight: 700; color: #1E1E1E; }}
nav ol {{ list-style: none; padding-left: 0; }}
nav ol ol {{ list-style: none; padding-left: 1.2em; }}
nav li {{ margin: 0.38em 0; }}
nav a {{ text-decoration: none; color: #1E1E1E; }}

@media (prefers-color-scheme: dark) {{
  body, .cover-body {{
    background-color: #161618;
    color: #E5E2DC;
  }}
  .tp-subtitle, .part-theme, .copyright-box, .signature {{ color: #B8B2A8; }}
  .tp-kicker, .colophon-my, .speaker-primary {{ color: #D8B4A0; }}
  .speaker-secondary {{ color: #CBD5E1; }}
  .part-title, h1.major-heading, h2.section-heading, nav a {{ color: #E5E2DC; }}
  p.narrator {{ color: #CFC9BE; border-left-color: #52525B; }}
  blockquote.md-quote {{ color: #CFC9BE; border-left-color: #D8B4A0; }}
  hr.scene-break {{ border-top-color: #52525B; }}
  table.md-table th, table.md-table td {{ border-color: #3F3F46; }}
  table.md-table th {{ background-color: #27272A; color: #E5E2DC; }}
  .tp-rule, .part-rule, h1.major-heading, h2.section-heading {{ border-color: #D8B4A0; }}
}}
"""


def _xhtml_doc(title: str, body: str, body_class: str = "") -> str:
    cls_attr = f' class="{body_class}"' if body_class else ""
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="my" lang="my">\n'
        "<head>\n"
        f"  <title>{html.escape(title)}</title>\n"
        '  <meta charset="utf-8" />\n'
        '  <link rel="stylesheet" type="text/css" href="styles/book.css" />\n'
        "</head>\n"
        f"<body{cls_attr}>\n{body}\n</body>\n</html>\n"
    )


def build_clean_epub(
    parts: list[PartDoc],
    config: dict[str, Any],
    output_epub: str | Path,
    *,
    cover_image_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compile clean reflowable EPUB 3 with Pyan So Light/Dark CSS and strict XML checks."""
    out_ep = Path(output_epub)
    out_ep.parent.mkdir(parents=True, exist_ok=True)

    book_meta = config.get("book", {})
    theme = config.get("theme", {})
    title_my = str(book_meta.get("title_my") or book_meta.get("title_en") or "Untitled")
    subtitle_my = str(book_meta.get("subtitle_my", ""))
    title_en = str(book_meta.get("title_en", ""))
    author_my = str(book_meta.get("author_my") or book_meta.get("author_en") or "")
    author_en = str(book_meta.get("author_en", ""))
    kicker_my = str(book_meta.get("kicker_my", "ဒစ်ဂျစ်တယ် ဘာသာပြန်စာအုပ်"))
    edition_label = str(book_meta.get("edition_label_my", "မြန်မာဘာသာပြန်"))
    original_year = str(book_meta.get("original_year_my", ""))
    imprint_colophon = bool(theme.get("imprint_colophon", True))

    paper_hex = "#FFFFFF" if str(theme.get("paper", "cream")).lower() == "white" else "#F9F6F0"
    accent_key = str(theme.get("accent") or book_meta.get("genre") or "default").lower()
    accent_hex = accent_key if accent_key.startswith("#") else GENRE_ACCENTS.get(accent_key, GENRE_ACCENTS["default"])

    book_uuid = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_DNS, f'pyan-so.{title_en or title_my}.my.v1')}"
    modified_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    files_to_write: list[tuple[str, bytes]] = []
    manifest_items: list[tuple[str, str, str, str]] = []
    spine_ids: list[str] = []

    def add_xhtml(item_id: str, fname: str, title: str, body: str, body_class: str = "") -> None:
        doc = _xhtml_doc(title, body, body_class=body_class)
        ET.fromstring(doc.encode("utf-8"))
        files_to_write.append((f"OEBPS/{fname}", doc.encode("utf-8")))
        manifest_items.append((item_id, fname, "application/xhtml+xml", ""))
        spine_ids.append(item_id)

    # Cover (if rendered image exists)
    has_cover = bool(cover_image_path and Path(cover_image_path).is_file())
    if has_cover:
        cpath = Path(cover_image_path)  # type: ignore[arg-type]
        ext = cpath.suffix.lower()
        mtype = "image/png" if ext == ".png" else "image/jpeg"
        cname = f"cover{ext if ext in ('.png', '.jpg', '.jpeg') else '.jpg'}"
        files_to_write.append((f"OEBPS/images/{cname}", cpath.read_bytes()))
        manifest_items.append(("cover-img", f"images/{cname}", mtype, "cover-image"))
        add_xhtml(
            "cover",
            "cover.xhtml",
            title_my,
            f'<div class="cover-body"><img class="cover-img" src="images/{cname}" alt="{html.escape(title_my)}" /></div>',
            body_class="cover-body",
        )

    add_xhtml(
        "half_title",
        "half_title.xhtml",
        title_my,
        f'<div class="center-page"><div class="tp-title">{html.escape(title_my)}</div><hr class="tp-rule" /></div>',
    )
    add_xhtml(
        "titlepage",
        "titlepage.xhtml",
        title_my,
        f'<div class="center-page">'
        f'<div class="tp-kicker">{html.escape(kicker_my)}</div>'
        f'<div class="tp-title">{html.escape(title_my)}</div>'
        + (f'<div class="tp-subtitle">{html.escape(subtitle_my)}</div>' if subtitle_my else "")
        + '<hr class="tp-rule" />'
        + (f'<div class="tp-authors">{html.escape(author_my)}</div>' if author_my else "")
        + (f'<div class="tp-authors-en">{html.escape(author_en.upper())}</div>' if author_en else "")
        + f'<p style="margin-top:2.8em;color:#57534E;font-size:0.85em;">{html.escape(edition_label)}</p>'
        + "</div>",
    )

    colophon_html = ""
    if imprint_colophon:
        colophon_html = (
            '<div class="colophon-brand">'
            '<div class="colophon-my">ပြန်ဆို</div>'
            '<div class="colophon-en">PYAN SO</div>'
            '<p style="font-size:0.82em;margin-top:0.3em;">ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်</p>'
            "</div>"
        )
    orig_lines = []
    if title_en:
        orig_lines.append(f"မူရင်းစာအုပ် — <em>{html.escape(title_en)}</em>")
    if author_en:
        orig_lines.append(f"မူရင်းစာရေးဆရာ — {html.escape(author_en)}")
    if original_year:
        orig_lines.append(f"မူရင်းထုတ်ဝေနှစ် — {html.escape(original_year)}")
    orig_block = "<br/>".join(orig_lines)
    add_xhtml(
        "copyright",
        "copyright.xhtml",
        "Copyright",
        '<div class="copyright-box">'
        f'<p><strong>{html.escape(title_my)}</strong>'
        + (f"<br/>{html.escape(subtitle_my)}" if subtitle_my else "")
        + "</p>"
        '<hr class="tp-rule" style="margin:1em 0;" />'
        + (f"<p>{orig_block}</p>" if orig_block else "")
        + "<p>ဤမြန်မာဘာသာပြန် စာအုပ်သည် ကိုယ်ပိုင်လေ့လာဖတ်ရှုရန် စီစဉ်ထားသော မူဖြစ်ပါသည်။ မူပိုင်ခွင့်အားလုံးသည် မူရင်းစာရေးဆရာများနှင့် ထုတ်ဝေသူများထံတွင် တည်ရှိပါသည်။</p>"
        + colophon_html
        + "</div>",
    )

    nav_lis: list[str] = []
    ncx_points: list[str] = []
    play_order = 1

    diagram_registry: dict[str, str] = {}
    diagram_counter = [0]

    def _rewrite_diagrams(raw_html: str) -> str:
        def _repl(m: re.Match[str]) -> str:
            tag_txt = m.group(0)
            dm = re.search(r'data-epub-src="([^"]+)"', tag_txt)
            if not dm:
                return tag_txt
            abs_path = Path(html.unescape(dm.group(1)))
            if not abs_path.is_file():
                return tag_txt
            key = str(abs_path.resolve())
            if key not in diagram_registry:
                diagram_counter[0] += 1
                ext = abs_path.suffix.lower()
                if ext not in (".png", ".jpg", ".jpeg", ".gif", ".svg"):
                    ext = ".jpg"
                mtype = {
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".gif": "image/gif",
                    ".svg": "image/svg+xml",
                }[ext]
                safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", abs_path.stem).strip("_") or f"fig_{diagram_counter[0]}"
                rel_href = f"images/diagrams/{diagram_counter[0]:02d}_{safe_name}{ext}"
                diagram_registry[key] = rel_href
                files_to_write.append((f"OEBPS/{rel_href}", abs_path.read_bytes()))
                manifest_items.append((f"diag-{diagram_counter[0]:02d}", rel_href, mtype, ""))
            rel_href = diagram_registry[key]
            cleaned = re.sub(r'\s*data-epub-src="[^"]*"', "", tag_txt)
            cleaned = re.sub(r'src="[^"]*"', f'src="{html.escape(rel_href)}"', cleaned)
            return cleaned

        return re.sub(r"<img\b[^>]*>", _repl, raw_html)

    for p in parts:
        fname = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', p.slug)}.xhtml"
        if p.kind in ("front_essay", "intro") and len(p.sections) == 1:
            sec = p.sections[0]
            body = _rewrite_diagrams(
                f'<h1 id="{html.escape(sec.anchor)}" class="major-heading">{html.escape(sec.title)}</h1>\n'
                + "\n".join(sec.blocks_html)
            )
            add_xhtml(p.slug, fname, sec.title, body)
            nav_lis.append(f'<li><a href="{fname}">{html.escape(sec.title)}</a></li>')
            ncx_points.append(
                f'<navPoint id="np-{play_order}" playOrder="{play_order}">'
                f'<navLabel><text>{html.escape(sec.title)}</text></navLabel><content src="{fname}"/></navPoint>'
            )
            play_order += 1
        else:
            head_title = f"{p.label} — {p.theme}" if p.theme else p.label
            blocks: list[str] = []
            if p.kind == "afterword":
                blocks.append(f'<h1 class="major-heading">{html.escape(head_title)}</h1>')
            else:
                motif_html = f'<div class="part-motif">{html.escape(p.motif)}</div>' if p.motif else ""
                theme_html = f'<div class="part-theme">{html.escape(p.theme)}</div>' if p.theme else ""
                blocks.append(
                    f'<div class="part-header">{motif_html}'
                    f'<div class="part-title">{html.escape(p.label)}</div>'
                    '<hr class="part-rule" />'
                    f"{theme_html}</div>"
                )
            blocks.extend(p.preamble_html)
            sub_nav: list[str] = []
            sub_ncx: list[str] = []
            part_po = play_order
            play_order += 1
            for sec in p.sections:
                blocks.append(f'<h2 id="{html.escape(sec.anchor)}" class="section-heading">{html.escape(sec.title)}</h2>')
                blocks.extend(sec.blocks_html)
                sub_nav.append(f'<li><a href="{fname}#{html.escape(sec.anchor)}">{html.escape(sec.title)}</a></li>')
                sub_ncx.append(
                    f'<navPoint id="np-{play_order}" playOrder="{play_order}">'
                    f'<navLabel><text>{html.escape(sec.title)}</text></navLabel><content src="{fname}#{html.escape(sec.anchor)}"/></navPoint>'
                )
                play_order += 1
            add_xhtml(p.slug, fname, head_title, _rewrite_diagrams("\n".join(blocks)))
            nav_lis.append(
                f'<li><a href="{fname}">{html.escape(head_title)}</a>'
                + (f'<ol>{"".join(sub_nav)}</ol>' if sub_nav else "")
                + "</li>"
            )
            ncx_points.append(
                f'<navPoint id="np-{part_po}" playOrder="{part_po}">'
                f'<navLabel><text>{html.escape(head_title)}</text></navLabel><content src="{fname}"/>{"".join(sub_ncx)}</navPoint>'
            )

    nav_doc = _xhtml_doc(
        "မာတိကာ",
        f'<nav epub:type="toc" id="toc"><h1 class="major-heading">မာတိကာ</h1><ol>{"".join(nav_lis)}</ol></nav>\n',
    )
    ET.fromstring(nav_doc.encode("utf-8"))
    files_to_write.append(("OEBPS/nav.xhtml", nav_doc.encode("utf-8")))
    manifest_items.append(("nav", "nav.xhtml", "application/xhtml+xml", "nav"))

    ncx_doc = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        f'<head><meta name="dtb:uid" content="{book_uuid}"/>'
        '<meta name="dtb:depth" content="2"/>'
        '<meta name="dtb:totalPageCount" content="0"/>'
        '<meta name="dtb:maxPageNumber" content="0"/></head>\n'
        f"<docTitle><text>{html.escape(title_my)}</text></docTitle>\n"
        f'<navMap>{"".join(ncx_points)}</navMap>\n'
        "</ncx>\n"
    )
    ET.fromstring(ncx_doc.encode("utf-8"))
    files_to_write.append(("OEBPS/toc.ncx", ncx_doc.encode("utf-8")))
    manifest_items.append(("ncx", "toc.ncx", "application/x-dtbncx+xml", ""))

    # Embed Myanmar fonts
    fonts_map = find_myanmar_fonts()
    embedded_font_names: list[str] = []
    for fname, fpath in fonts_map.items():
        fp = Path(fpath)
        if fp.is_file():
            files_to_write.append((f"OEBPS/fonts/{fname}", fp.read_bytes()))
            manifest_items.append(("font-" + re.sub(r"[^a-z0-9]+", "-", fp.stem.lower()), f"fonts/{fname}", "font/ttf", ""))
            embedded_font_names.append(fname)

    epub_css = _build_epub_css(paper_hex, accent_hex, embedded_font_names)
    files_to_write.append(("OEBPS/styles/book.css", epub_css.encode("utf-8")))
    manifest_items.append(("css", "styles/book.css", "text/css", ""))

    manifest_xml = "\n    ".join(
        f'<item id="{iid}" href="{href}" media-type="{mtype}"' + (f' properties="{props}"' if props else "") + "/>"
        for iid, href, mtype, props in manifest_items
    )
    spine_xml = "\n    ".join(f'<itemref idref="{sid}"/>' for sid in spine_ids)
    full_title = f"{title_my} ({title_en})" if (title_en and title_en != title_my) else title_my
    authors_xml = ""
    if author_en:
        for idx, au in enumerate(re.split(r"\s*(?:&|,|\band\b)\s*", author_en), 1):
            au_clean = au.strip()
            if au_clean:
                authors_xml += f'\n    <dc:creator id="c{idx}">{html.escape(au_clean)}</dc:creator>'
    elif author_my:
        authors_xml = f'\n    <dc:creator id="c1">{html.escape(author_my)}</dc:creator>'

    cover_meta = '\n    <meta name="cover" content="cover-img"/>' if has_cover else ""
    opf_doc = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id" xml:lang="my">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="pub-id">{book_uuid}</dc:identifier>
    <dc:title>{html.escape(full_title)}</dc:title>{authors_xml}
    <dc:language>my</dc:language>
    <dc:description>{html.escape(subtitle_my or full_title)}</dc:description>
    <dc:publisher>ပြန်ဆို (Pyan So)</dc:publisher>
    <meta property="dcterms:modified">{modified_iso}</meta>{cover_meta}
  </metadata>
  <manifest>
    {manifest_xml}
  </manifest>
  <spine toc="ncx">
    {spine_xml}
  </spine>
</package>
"""
    ET.fromstring(opf_doc.encode("utf-8"))
    files_to_write.append(("OEBPS/content.opf", opf_doc.encode("utf-8")))

    container_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        '  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>\n'
        "</container>\n"
    )
    ET.fromstring(container_xml.encode("utf-8"))

    with zipfile.ZipFile(out_ep, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for arcname, data in files_to_write:
            zf.writestr(arcname, data, compress_type=zipfile.ZIP_DEFLATED)

    validation = validate_epub_archive(out_ep)
    return {
        "output_epub": str(out_ep),
        "bytes": out_ep.stat().st_size,
        "fonts_embedded": embedded_font_names,
        "validation": validation,
    }
