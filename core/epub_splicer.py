"""Lossless Original-XHTML EPUB splice engine & strict archive validator.

Keeps the LLM completely away from raw XML: translated segment JSONs (`*.my.json`)
are validated against inline placeholder manifests BEFORE mutating any XHTML tree.
Preserves images, tables, footnotes, SVGs, CSS, and internal hyperlinks.
"""

from __future__ import annotations

import html
import json
import posixpath
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from core.env import find_myanmar_fonts
from core.ingest import (
    DC_NS,
    EPUB_NS,
    OPF_NS,
    XHTML_NS,
    _read_opf_info,
    iter_translatable_elements,
    local_tag,
    parse_xml_bytes,
)
from core.qa import PLACEHOLDER_RE, validate_placeholders

GENRE_ACCENTS = {
    "default": "#1F4E3D",
    "fiction": "#1F4E3D",
    "literary": "#7A2021",
    "philosophy": "#7A2021",
    "psychology": "#1D3557",
    "self-growth": "#1D3557",
    "business": "#6B4423",
    "history": "#6B4423",
}


class SpliceValidationError(ValueError):
    """Raised when translated segment JSON violates its placeholder/DOM contract."""


def build_pyanso_splice_css(genre: str = "default", fonts_embedded: bool = True) -> str:
    accent = GENRE_ACCENTS.get(genre, GENRE_ACCENTS["default"])
    font_faces = ""
    if fonts_embedded:
        font_faces = """
@font-face {
  font-family: "NotoSansMyanmar";
  src: url("../fonts/NotoSansMyanmar-Regular.ttf") format("truetype");
  font-weight: 400;
  font-style: normal;
}
@font-face {
  font-family: "NotoSansMyanmar";
  src: url("../fonts/NotoSansMyanmar-Bold.ttf") format("truetype");
  font-weight: 700;
  font-style: normal;
}
@font-face {
  font-family: "NotoSerifMyanmar";
  src: url("../fonts/NotoSerifMyanmar-Bold.ttf") format("truetype");
  font-weight: 700;
  font-style: normal;
}
"""
    return f"""{font_faces}
@font-face {{
  font-family: "PyanSoLatin";
  src: local("Georgia"), local("Liberation Serif"), local("Times New Roman"), local("Helvetica Neue"), local("Arial");
  unicode-range: U+0030-0039, U+0041-005A, U+0061-007A;
  size-adjust: 88%;
}}
html, body {{
  font-family: "PyanSoLatin", "NotoSansMyanmar", "Noto Sans Myanmar", "Padauk", sans-serif !important;
  line-height: 1.85 !important;
  text-align: left !important;
  background-color: #F9F6F0;
  color: #1E1E1E;
}}
h1, h2, h3 {{
  font-family: "NotoSerifMyanmar", "Noto Serif Myanmar", "NotoSansMyanmar", serif !important;
  font-weight: 700 !important;
  color: {accent};
  text-align: left;
}}
a {{
  color: {accent};
}}
@media (prefers-color-scheme: dark) {{
  html, body {{
    background-color: #161618 !important;
    color: #E5E2DC !important;
  }}
  h1, h2, h3, a {{
    color: #D8B4A0 !important;
  }}
}}
"""


def _append_text(parent: ET.Element, text: str) -> None:
    if not text:
        return
    if len(parent) == 0:
        parent.text = (parent.text or "") + text
    else:
        last = parent[-1]
        last.tail = (last.tail or "") + text


def apply_placeholder_stream(
    target_elem: ET.Element,
    burmese_text: str,
    inline_map: dict[str, dict[str, Any]],
    *,
    source_text: str | None = None,
    seg_id: str = "",
) -> None:
    """Validate and rebuild `target_elem`'s text & inline child tree from placeholder text."""
    if source_text is not None:
        errs = validate_placeholders(source_text, burmese_text)
        if errs:
            raise SpliceValidationError(f"Segment {seg_id}: placeholder mismatch ({'; '.join(errs)})")

    # Clear existing text & children while preserving target_elem's tag & attrib
    target_elem.text = None
    for child in list(target_elem):
        target_elem.remove(child)

    stack: list[tuple[str | None, ET.Element]] = [(None, target_elem)]
    pos = 0
    for m in PLACEHOLDER_RE.finditer(burmese_text):
        chunk = burmese_text[pos : m.start()]
        _append_text(stack[-1][1], chunk)
        pos = m.end()

        kind, tid = m.group(1), m.group(2)
        if kind == "void":
            meta = inline_map.get(tid)
            if not meta or meta.get("kind") != "void":
                raise SpliceValidationError(f"Segment {seg_id}: unknown void placeholder [[void:{tid}]]")
            void_el = ET.fromstring(meta["xml"].encode("utf-8"))
            void_el.tail = None
            stack[-1][1].append(void_el)
        elif kind == "t":
            meta = inline_map.get(tid)
            if not meta or meta.get("kind") != "wrap":
                raise SpliceValidationError(f"Segment {seg_id}: unknown wrap placeholder [[t:{tid}]]")
            wrap_el = ET.Element(meta["tag"], dict(meta.get("attrib", {})))
            stack[-1][1].append(wrap_el)
            stack.append((tid, wrap_el))
        elif kind == "/t":
            if len(stack) <= 1 or stack[-1][0] != tid:
                raise SpliceValidationError(f"Segment {seg_id}: unbalanced closing placeholder [[/t:{tid}]]")
            stack.pop()

    _append_text(stack[-1][1], burmese_text[pos:])
    if len(stack) != 1:
        unclosed = [tid for tid, _ in stack[1:]]
        raise SpliceValidationError(f"Segment {seg_id}: unclosed placeholder(s) {unclosed}")


def _update_opf_metadata_and_manifest(
    opf_bytes: bytes,
    *,
    title_my: str | None,
    css_href_rel: str,
    font_hrefs_rel: list[str],
) -> bytes:
    root = parse_xml_bytes(opf_bytes)
    lang_found = False
    for elem in root.iter():
        lt = local_tag(elem.tag)
        if lt == "language":
            elem.text = "my"
            lang_found = True
        elif lt == "title" and title_my:
            elem.text = title_my
    if not lang_found:
        for elem in root.iter():
            if local_tag(elem.tag) == "metadata":
                lang_el = ET.SubElement(elem, f"{{{DC_NS}}}language")
                lang_el.text = "my"
                break

    manifest_el = None
    existing_hrefs: set[str] = set()
    existing_ids: set[str] = set()
    for elem in root.iter():
        if local_tag(elem.tag) == "manifest":
            manifest_el = elem
        elif local_tag(elem.tag) == "item":
            existing_hrefs.add(elem.attrib.get("href", ""))
            existing_ids.add(elem.attrib.get("id", ""))

    if manifest_el is not None:
        item_tag = f"{{{OPF_NS}}}item" if OPF_NS in manifest_el.tag else "item"
        if css_href_rel not in existing_hrefs:
            iid = "pyanso-css"
            while iid in existing_ids:
                iid += "_x"
            ET.SubElement(manifest_el, item_tag, {
                "id": iid,
                "href": css_href_rel,
                "media-type": "text/css",
            })
            existing_ids.add(iid)
        for fh in font_hrefs_rel:
            if fh in existing_hrefs:
                continue
            fid = "pyanso-font-" + re.sub(r"[^a-z0-9]+", "-", Path(fh).stem.lower()).strip("-")
            while fid in existing_ids:
                fid += "_x"
            ET.SubElement(manifest_el, item_tag, {
                "id": fid,
                "href": fh,
                "media-type": "font/ttf",
            })
            existing_ids.add(fid)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _translate_toc_labels(raw_bytes: bytes, toc_translations: dict[str, str]) -> bytes:
    if not toc_translations:
        return raw_bytes
    root = parse_xml_bytes(raw_bytes)
    for elem in root.iter():
        lt = local_tag(elem.tag)
        if lt in ("a", "text"):
            cur = (elem.text or "").strip()
            if cur in toc_translations and len(elem) == 0:
                elem.text = toc_translations[cur]
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def validate_epub_archive(epub_path: str | Path) -> dict[str, Any]:
    """Validate EPUB container order, XML well-formedness, and internal asset/link targets."""
    ep = Path(epub_path)
    xml_count = 0
    broken_links: list[str] = []
    with zipfile.ZipFile(ep, "r") as zf:
        names = zf.namelist()
        if not names or names[0] != "mimetype":
            raise ValueError("EPUB validation failed: 'mimetype' must be the first archive entry")
        mt_info = zf.getinfo("mimetype")
        if mt_info.compress_type != zipfile.ZIP_STORED:
            raise ValueError("EPUB validation failed: 'mimetype' must be uncompressed (ZIP_STORED)")
        name_set = set(names)

        for name in names:
            if name.endswith((".xhtml", ".xml", ".opf", ".ncx")):
                raw = zf.read(name)
                root = ET.fromstring(raw)
                xml_count += 1
                if name.endswith(".xhtml"):
                    base_dir = posixpath.dirname(name)
                    for el in root.iter():
                        lt = local_tag(el.tag)
                        attr_val = None
                        if lt == "img":
                            attr_val = el.attrib.get("src")
                        elif lt in ("link", "a"):
                            attr_val = el.attrib.get("href")
                        if not attr_val:
                            continue
                        if attr_val.startswith(("http://", "https://", "mailto:", "data:", "#")):
                            continue
                        target_part = urllib.parse.unquote(attr_val.split("#", 1)[0])
                        if not target_part:
                            continue
                        resolved = posixpath.normpath(posixpath.join(base_dir, target_part)) if base_dir else posixpath.normpath(target_part)
                        if resolved not in name_set:
                            broken_links.append(f"{name} -> {attr_val} (resolved: {resolved})")

    if broken_links:
        raise ValueError(f"EPUB broken internal links detected: {broken_links[:5]}")
    return {"valid": True, "xml_files_checked": xml_count, "broken_links": []}


def _media_type_for_cover(path: Path) -> tuple[str, str]:
    ext = path.suffix.lower()
    if ext == ".png":
        return ".png", "image/png"
    if ext in (".jpg", ".jpeg"):
        return ".jpg", "image/jpeg"
    if ext == ".webp":
        return ".webp", "image/webp"
    return ".jpg", "image/jpeg"


def _rewrite_cover_references(raw_bytes: bytes, old_basename: str, new_basename: str) -> bytes:
    """Update XHTML img/image src references when a replaced cover changes extension."""
    if old_basename == new_basename:
        return raw_bytes
    root = parse_xml_bytes(raw_bytes)
    changed = False
    for el in root.iter():
        lt = local_tag(el.tag)
        if lt in ("img", "image"):
            for attr in ("src", "{http://www.w3.org/1999/xlink}href", "href"):
                val = el.attrib.get(attr)
                if not val:
                    continue
                if val == old_basename or val.endswith("/" + old_basename):
                    prefix = val[: len(val) - len(old_basename)]
                    el.set(attr, prefix + new_basename)
                    changed = True
    if not changed:
        return raw_bytes
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def splice_epub(
    source_epub: str | Path,
    segments_dir: str | Path,
    output_epub: str | Path,
    *,
    title_my: str | None = None,
    toc_translations: dict[str, str] | None = None,
    genre: str = "default",
    embed_fonts: bool = True,
    cover_image: str | Path | None = None,
) -> dict[str, Any]:
    """Splice translated `segments/*.my.json` files back into the original EPUB losslessly."""
    from core.ingest import detect_epub_cover

    src_ep = Path(source_epub)
    sdir = Path(segments_dir)
    out_ep = Path(output_epub)
    out_ep.parent.mkdir(parents=True, exist_ok=True)

    # Load all translated *.my.json paired with their *.source.json
    translations_by_archive: dict[str, dict[str, Any]] = {}
    for my_path in sorted(sdir.glob("*.my.json")):
        my_data = json.loads(my_path.read_text(encoding="utf-8"))
        src_json_path = Path(str(my_path).replace(".my.json", ".source.json"))
        if not src_json_path.is_file():
            raise FileNotFoundError(f"Missing matching source manifest for {my_path.name}: {src_json_path}")
        src_data = json.loads(src_json_path.read_text(encoding="utf-8"))
        arch = src_data["archive_path"]
        translations_by_archive[arch] = {
            "source": src_data,
            "target": my_data,
        }

    # Resolve Myanmar fonts if embedding
    font_map = find_myanmar_fonts() if embed_fonts else {}
    embed_list = [
        (name, Path(fp))
        for name, fp in font_map.items()
        if name in ("NotoSansMyanmar-Regular.ttf", "NotoSansMyanmar-Bold.ttf", "NotoSerifMyanmar-Bold.ttf")
        and Path(fp).is_file()
    ]
    has_embedded_fonts = bool(embed_list)

    new_cover_path = Path(cover_image) if cover_image else None
    if new_cover_path is not None and not new_cover_path.is_file():
        raise FileNotFoundError(f"Cover image not found: {new_cover_path}")

    spliced_files = 0
    spliced_segments = 0
    cover_replaced = False

    with zipfile.ZipFile(src_ep, "r") as zin:
        opf = _read_opf_info(zin)
        opf_dir = opf["opf_dir"]
        existing_cover = detect_epub_cover(zin, opf) if new_cover_path else None

        cover_old_arc = ""
        cover_new_arc = ""
        cover_new_href_opf = ""
        cover_new_mtype = ""
        cover_new_bytes = b""
        cover_inject_new = False
        if new_cover_path is not None:
            new_ext, cover_new_mtype = _media_type_for_cover(new_cover_path)
            cover_new_bytes = new_cover_path.read_bytes()
            if existing_cover:
                cover_old_arc = existing_cover["full_path"]
                old_dir = posixpath.dirname(cover_old_arc)
                old_stem = Path(cover_old_arc).stem
                new_fname = f"{old_stem}{new_ext}"
                cover_new_arc = posixpath.join(old_dir, new_fname) if old_dir else new_fname
                cover_new_href_opf = posixpath.relpath(cover_new_arc, opf_dir or ".")
            else:
                cover_inject_new = True
                cover_new_href_opf = f"images/pyanso_cover{new_ext}"
                cover_new_arc = posixpath.join(opf_dir, cover_new_href_opf) if opf_dir else cover_new_href_opf

        css_rel_opf = "styles/pyan-so-my.css"
        css_arc = posixpath.join(opf_dir, css_rel_opf) if opf_dir else css_rel_opf
        font_rels_opf: list[str] = []
        font_arcs: list[tuple[str, bytes]] = []
        for fname, fpath in embed_list:
            rel = f"fonts/{fname}"
            arc = posixpath.join(opf_dir, rel) if opf_dir else rel
            font_rels_opf.append(rel)
            font_arcs.append((arc, fpath.read_bytes()))

        css_bytes = build_pyanso_splice_css(genre=genre, fonts_embedded=has_embedded_fonts).encode("utf-8")

        with zipfile.ZipFile(out_ep, "w") as zout:
            # 1. Always write uncompressed mimetype first
            zout.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)

            written_arcs = {"mimetype"}
            for info in zin.infolist():
                name = info.filename
                if name == "mimetype":
                    continue
                if cover_old_arc and name == cover_old_arc:
                    zout.writestr(cover_new_arc, cover_new_bytes, compress_type=zipfile.ZIP_DEFLATED)
                    written_arcs.add(cover_new_arc)
                    cover_replaced = True
                    continue

                raw = zin.read(name)

                if name == opf["opf_path"]:
                    raw = _update_opf_metadata_and_manifest(
                        raw,
                        title_my=title_my,
                        css_href_rel=css_rel_opf,
                        font_hrefs_rel=font_rels_opf,
                    )
                    if new_cover_path is not None:
                        opf_root = parse_xml_bytes(raw)
                        if existing_cover:
                            for el in opf_root.iter():
                                if local_tag(el.tag) == "item" and el.attrib.get("id") == existing_cover["id"]:
                                    el.set("href", cover_new_href_opf)
                                    el.set("media-type", cover_new_mtype)
                                    break
                        elif cover_inject_new:
                            manifest_el = next((el for el in opf_root.iter() if local_tag(el.tag) == "manifest"), None)
                            metadata_el = next((el for el in opf_root.iter() if local_tag(el.tag) == "metadata"), None)
                            if manifest_el is not None:
                                existing_ids = {el.attrib.get("id", "") for el in opf_root.iter() if local_tag(el.tag) == "item"}
                                cid = "pyanso-cover-img"
                                while cid in existing_ids:
                                    cid += "_x"
                                item_tag = f"{{{OPF_NS}}}item" if OPF_NS in manifest_el.tag else "item"
                                item_attrs = {
                                    "id": cid,
                                    "href": cover_new_href_opf,
                                    "media-type": cover_new_mtype,
                                }
                                if str(opf.get("opf_version", "")).startswith("3"):
                                    item_attrs["properties"] = "cover-image"
                                ET.SubElement(manifest_el, item_tag, item_attrs)
                                if metadata_el is not None and not opf.get("cover_meta_id"):
                                    meta_tag = f"{{{OPF_NS}}}meta" if OPF_NS in opf_root.tag else "meta"
                                    ET.SubElement(metadata_el, meta_tag, {"name": "cover", "content": cid})
                        raw = ET.tostring(opf_root, encoding="utf-8", xml_declaration=True)
                elif name in (opf.get("nav_path"), opf.get("ncx_path")) and toc_translations:
                    raw = _translate_toc_labels(raw, toc_translations)
                elif name in translations_by_archive:
                    bundle = translations_by_archive[name]
                    src_segs = {s["id"]: s for s in bundle["source"]["segments"]}
                    tgt_segs = {s["id"]: s for s in bundle["target"]["segments"]}
                    root = parse_xml_bytes(raw)
                    nodes = dict(iter_translatable_elements(root))
                    for sid, s_meta in src_segs.items():
                        dom_path = s_meta["dom_path"]
                        if dom_path not in nodes:
                            raise SpliceValidationError(f"{name}: dom_path '{dom_path}' not found for {sid}")
                        if sid not in tgt_segs:
                            raise SpliceValidationError(f"{name}: missing translation for {sid}")
                        burmese = str(tgt_segs[sid].get("burmese", tgt_segs[sid].get("text", "")))
                        apply_placeholder_stream(
                            nodes[dom_path],
                            burmese,
                            s_meta.get("inline_map", {}),
                            source_text=s_meta["text"],
                            seg_id=sid,
                        )
                        spliced_segments += 1

                    # Mark document language as Burmese & link pyan-so-my.css
                    root.set("{http://www.w3.org/XML/1998/namespace}lang", "my")
                    root.set("lang", "my")
                    head = next((el for el in root if local_tag(el.tag) == "head"), None)
                    if head is not None:
                        rel_css = posixpath.relpath(css_arc, posixpath.dirname(name) or ".")
                        link_tag = f"{{{XHTML_NS}}}link" if XHTML_NS in head.tag else "link"
                        ET.SubElement(head, link_tag, {
                            "rel": "stylesheet",
                            "type": "text/css",
                            "href": rel_css,
                        })
                    raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                    if cover_old_arc and cover_new_arc != cover_old_arc:
                        raw = _rewrite_cover_references(raw, Path(cover_old_arc).name, Path(cover_new_arc).name)
                    spliced_files += 1
                elif cover_old_arc and cover_new_arc != cover_old_arc and name.endswith(".xhtml"):
                    raw = _rewrite_cover_references(raw, Path(cover_old_arc).name, Path(cover_new_arc).name)

                zout.writestr(name, raw, compress_type=zipfile.ZIP_DEFLATED)
                written_arcs.add(name)

            if cover_inject_new and cover_new_arc not in written_arcs:
                zout.writestr(cover_new_arc, cover_new_bytes, compress_type=zipfile.ZIP_DEFLATED)
                written_arcs.add(cover_new_arc)
                cover_replaced = True
            if css_arc not in written_arcs:
                zout.writestr(css_arc, css_bytes, compress_type=zipfile.ZIP_DEFLATED)
            for farc, fbytes in font_arcs:
                if farc not in written_arcs:
                    zout.writestr(farc, fbytes, compress_type=zipfile.ZIP_DEFLATED)

    validation = validate_epub_archive(out_ep)
    return {
        "source_epub": str(src_ep),
        "output_epub": str(out_ep),
        "bytes": out_ep.stat().st_size,
        "spliced_files": spliced_files,
        "spliced_segments": spliced_segments,
        "cover_replaced": cover_replaced,
        "fonts_embedded": [fn for fn, _ in embed_list],
        "validation": validation,
    }
