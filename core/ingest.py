"""Dual-mode book ingestion for ပြန်ဆို (Pyan So): EPUB 2/3 & Markdown/TXT.

100% Python 3.10+ stdlib:
- Converts non-XML HTML named entities (`&nbsp;`, `&mdash;`, `&rsquo;`, etc.) so
  `ET.fromstring()` never fails on real-world EPUB XHTML.
- Computes complexity metrics (images, tables, footnotes, dialogue turns) to
  route smartly between Mode A (Lossless Original-XHTML Splice) and Mode B
  (Print-Grade PDF + Clean Reflowable EPUB 3).
- Extracts Mode B Markdown session packets AND Mode A lossless XHTML DOM
  segment JSONs with `[[t:k]]...[[/t:k]]` / `[[void:k]]` placeholder manifests.
"""

from __future__ import annotations

import html
import html.entities
import json
import posixpath
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from core.glossary import format_glossary_markdown, load_glossary, slice_active_glossary
from core.qa import SRC_TURN_RE
from core.state import sha256_text

# Register standard EPUB/XHTML namespaces so ET preserves clean prefixes on serialization
XHTML_NS = "http://www.w3.org/1999/xhtml"
EPUB_NS = "http://www.idpf.org/2007/ops"
DC_NS = "http://purl.org/dc/elements/1.1/"
OPF_NS = "http://www.idpf.org/2007/opf"
NCX_NS = "http://www.daisy.org/z3986/2005/ncx/"
XLINK_NS = "http://www.w3.org/1999/xlink"
SVG_NS = "http://www.w3.org/2000/svg"
CONTAINER_NS = "urn:oasis:names:tc:opendocument:xmlns:container"

for _prefix, _uri in (
    ("", XHTML_NS),
    ("epub", EPUB_NS),
    ("dc", DC_NS),
    ("opf", OPF_NS),
    ("ncx", NCX_NS),
    ("xlink", XLINK_NS),
    ("svg", SVG_NS),
):
    ET.register_namespace(_prefix, _uri)

XML_BUILTIN_ENTITIES = {"amp", "lt", "gt", "quot", "apos"}
NAMED_ENTITY_RE = re.compile(r"&([A-Za-z][A-Za-z0-9]+);")

BOILERPLATE_TITLE_RE = re.compile(
    r"^(?:cover|title\s*page|copyright(?:\s*page)?|contents|table\s+of\s+contents|"
    r"about\s+the\s+author|acknowledg(?:e)?ments|dedication|index|colophon|"
    r"also\s+by|praise\s+for|newsletter|publisher)",
    re.IGNORECASE,
)

SKIP_TAGS = {"script", "style", "svg", "code", "pre", "math", "noscript"}
BLOCK_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "figcaption", "td", "th", "dt", "dd", "title"}
VOID_ATOMIC_TAGS = {"br", "img", "hr", "input", "meta", "link", "area", "base", "col", "embed", "param", "source", "track", "wbr"}

_PROPER_NOUN_STOPWORDS = frozenset({
    "The", "This", "That", "These", "Those", "They", "Their", "There", "Then", "Than",
    "When", "What", "Where", "Which", "While", "Who", "Whom", "Whose", "Why", "How",
    "But", "And", "For", "Nor", "Not", "Yet", "You", "Your", "Yours", "Our", "Ours",
    "His", "Her", "Hers", "Its", "She", "One", "Two", "Three", "Four", "Five", "Six",
    "Seven", "Eight", "Nine", "Ten", "Some", "Many", "Most", "More", "Much", "Very",
    "Just", "Also", "Even", "Only", "Here", "Now", "New", "Old", "All", "Any", "Each",
    "Every", "Few", "Other", "Others", "Such", "Same", "First", "Second", "Third",
    "Last", "Next", "Chapter", "Part", "Section", "Figure", "Table", "Note", "Notes",
    "Introduction", "Conclusion", "Preface", "Appendix", "Epilogue", "Prologue",
    "Contents", "Index", "Copyright", "Because", "However", "Instead", "Although",
    "Though", "After", "Before", "During", "Without", "Within", "Between", "Through",
    "About", "Above", "Below", "Under", "Over", "Into", "From", "With", "Until",
    "Since", "Never", "Always", "Often", "Sometimes", "Perhaps", "Maybe", "People",
    "Someone", "Everyone", "Anyone", "Nothing", "Something", "Everything", "Nobody",
    "Yes", "Well", "Let", "Don", "Can", "Will", "Would", "Could", "Should", "Must",
    "May", "Might", "Did", "Does", "Have", "Has", "Had", "Are", "Was", "Were", "Being",
    "Been", "Make", "Take", "Give", "Come", "Look", "Think", "Know", "Want", "Need",
    "Find", "Work", "Time", "Year", "Years", "Today", "World", "Life", "Way", "Day",
    "Days", "Man", "Woman", "Men", "Women", "Good", "Great", "Best", "Better", "Right",
    "Left", "Real", "True", "Big", "Small", "Long", "Short", "High", "Low", "Still",
    "Back", "Again", "Once", "Twice", "Wait", "Stop", "Sure", "Please", "Thank", "Thanks",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "June", "July", "August", "September",
    "October", "November", "December",
    "In", "On", "At", "To", "By", "Of", "As", "Or", "If", "So", "Up", "No", "Do", "Go",
    "My", "We", "He", "It", "Is", "An", "Be", "Me", "Us", "Am", "Oh", "Ah",
    "Later", "Soon", "Early", "Yesterday", "Tomorrow", "Finally", "Meanwhile",
    "Clearly", "Obviously", "Simply", "Actually", "Indeed", "Therefore", "Thus",
    "Hence", "Furthermore", "Moreover", "Otherwise", "Nevertheless", "Nonetheless",
    "Despite", "Unlike", "Like", "Across", "Along", "Around", "Behind", "Beyond",
})
_MULTI_PROPER_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9'’-]{1,}(?:\s+(?:of|the|and|de|van|von|la|le|del)?\s*[A-Z][A-Za-z0-9'’-]{1,}){0,3})\b"
)
_ROMAN_NUM_RE = re.compile(r"^[IVXLCDM]+$")


def extract_recurring_proper_nouns(
    chapter_texts: list[tuple[int, str]],
    *,
    min_chapters: int = 2,
    max_items: int = 80,
) -> list[dict[str, Any]]:
    """Zero-token sweep for recurring capitalized proper nouns across content chapters."""
    doc_chapters: dict[str, set[int]] = defaultdict(set)
    occurrences: Counter[str] = Counter()
    eff_min_ch = min_chapters if len(chapter_texts) >= min_chapters else 1
    min_occ = 1 if len(chapter_texts) >= min_chapters else 3

    for ch_idx, text in chapter_texts:
        for block in text.splitlines():
            s = block.strip()
            if not s or s.startswith("#"):
                continue
            for m in _MULTI_PROPER_RE.finditer(s):
                tok = re.sub(r"\s+", " ", m.group(1)).strip(" '’-.,;:!?")
                if not tok:
                    continue
                if " " in tok:
                    words = tok.split()
                    while words and (words[0] in _PROPER_NOUN_STOPWORDS or _ROMAN_NUM_RE.fullmatch(words[0])):
                        words.pop(0)
                    while words and (words[-1] in _PROPER_NOUN_STOPWORDS or _ROMAN_NUM_RE.fullmatch(words[-1])):
                        words.pop()
                    if not words:
                        continue
                    tok = " ".join(words)
                    if " " not in tok and len(tok) < 3:
                        continue
                else:
                    if len(tok) < 3 or tok in _PROPER_NOUN_STOPWORDS or _ROMAN_NUM_RE.fullmatch(tok):
                        continue
                    pos = m.start()
                    if pos == 0:
                        continue
                    prev_two = s[max(0, pos - 2) : pos]
                    prev_one = s[pos - 1]
                    if prev_two in (". ", "! ", "? ", ": ", "— ", '" ', "” ") or prev_one in ('"', "“", "(", "\n"):
                        continue
                doc_chapters[tok].add(ch_idx)
                occurrences[tok] += 1

    recurring: list[dict[str, Any]] = []
    for term, ch_set in doc_chapters.items():
        if len(ch_set) >= eff_min_ch and occurrences[term] >= min_occ:
            recurring.append({
                "term": term,
                "chapters": len(ch_set),
                "occurrences": occurrences[term],
            })
    recurring.sort(key=lambda item: (-item["chapters"], -item["occurrences"], item["term"]))
    return recurring[:max_items]


def local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def normalize_html_entities_for_xml(raw_xml: str) -> str:
    """Replace non-XML HTML named entities with numeric char references."""
    def _repl(m: re.Match[str]) -> str:
        name = m.group(1)
        if name in XML_BUILTIN_ENTITIES:
            return m.group(0)
        cp = html.entities.name2codepoint.get(name)
        if cp is not None:
            return f"&#{cp};"
        return m.group(0)

    return NAMED_ENTITY_RE.sub(_repl, raw_xml)


def parse_xml_bytes(data: bytes) -> ET.Element:
    text = data.decode("utf-8", errors="replace")
    # Strip BOM and DOCTYPE that can trip ET in unusual encodings
    if text.startswith("\ufeff"):
        text = text[1:]
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, count=1, flags=re.IGNORECASE)
    text = normalize_html_entities_for_xml(text)
    return ET.fromstring(text.encode("utf-8"))


def _read_opf_info(zf: zipfile.ZipFile) -> dict[str, Any]:
    container_root = parse_xml_bytes(zf.read("META-INF/container.xml"))
    rootfile = None
    for elem in container_root.iter():
        if local_tag(elem.tag) == "rootfile":
            rootfile = elem.attrib.get("full-path")
            if rootfile:
                break
    if not rootfile:
        raise ValueError("EPUB container.xml missing rootfile full-path")

    opf_dir = posixpath.dirname(rootfile)
    opf_root = parse_xml_bytes(zf.read(rootfile))
    opf_version = opf_root.attrib.get("version", "2.0")

    title = ""
    authors: list[str] = []
    language = ""
    manifest: dict[str, dict[str, str]] = {}
    spine_ids: list[str] = []
    ncx_id = ""
    nav_href = ""
    cover_meta_id = ""

    for elem in opf_root.iter():
        lt = local_tag(elem.tag)
        txt = (elem.text or "").strip()
        if lt == "title" and not title and txt:
            title = txt
        elif lt == "creator" and txt:
            authors.append(txt)
        elif lt == "language" and not language and txt:
            language = txt
        elif lt == "meta":
            mname = elem.attrib.get("name", "").strip().lower()
            mcontent = elem.attrib.get("content", "").strip()
            if mname == "cover" and mcontent and not cover_meta_id:
                cover_meta_id = mcontent
        elif lt == "item":
            iid = elem.attrib.get("id", "")
            href = urllib.parse.unquote(elem.attrib.get("href", ""))
            mtype = elem.attrib.get("media-type", "")
            props = elem.attrib.get("properties", "")
            if iid and href:
                full = posixpath.normpath(posixpath.join(opf_dir, href)) if opf_dir else posixpath.normpath(href)
                manifest[iid] = {"id": iid, "href": href, "full_path": full, "media_type": mtype, "properties": props}
                if "nav" in props.split():
                    nav_href = full
        elif lt == "spine":
            ncx_id = elem.attrib.get("toc", "")
        elif lt == "itemref":
            idref = elem.attrib.get("idref", "")
            if idref:
                spine_ids.append(idref)

    ncx_href = ""
    if ncx_id and ncx_id in manifest:
        ncx_href = manifest[ncx_id]["full_path"]
    else:
        for item in manifest.values():
            if item["media_type"] == "application/x-dtbncx+xml":
                ncx_href = item["full_path"]
                break

    return {
        "opf_path": rootfile,
        "opf_dir": opf_dir,
        "opf_version": opf_version,
        "title": title or "Untitled",
        "author": ", ".join(authors),
        "language": language,
        "manifest": manifest,
        "spine_ids": spine_ids,
        "nav_path": nav_href,
        "ncx_path": ncx_href,
        "cover_meta_id": cover_meta_id,
    }


def _extract_toc_titles(zf: zipfile.ZipFile, opf: dict[str, Any]) -> dict[str, str]:
    """Map archive file path -> TOC display title from EPUB 3 nav or EPUB 2 NCX."""
    titles: dict[str, str] = {}
    if opf.get("nav_path") and opf["nav_path"] in zf.namelist():
        try:
            nav_dir = posixpath.dirname(opf["nav_path"])
            root = parse_xml_bytes(zf.read(opf["nav_path"]))
            for nav in root.iter():
                if local_tag(nav.tag) == "nav":
                    etype = nav.attrib.get(f"{{{EPUB_NS}}}type", "") or nav.attrib.get("epub:type", "")
                    if "toc" in etype or not titles:
                        for a in nav.iter():
                            if local_tag(a.tag) == "a" and a.attrib.get("href"):
                                href = urllib.parse.unquote(a.attrib["href"]).split("#", 1)[0]
                                full = posixpath.normpath(posixpath.join(nav_dir, href)) if nav_dir else posixpath.normpath(href)
                                label = re.sub(r"\s+", " ", "".join(a.itertext())).strip()
                                if label and full not in titles:
                                    titles[full] = label
        except ET.ParseError:
            pass
    if opf.get("ncx_path") and opf["ncx_path"] in zf.namelist():
        try:
            ncx_dir = posixpath.dirname(opf["ncx_path"])
            root = parse_xml_bytes(zf.read(opf["ncx_path"]))
            for np in root.iter():
                if local_tag(np.tag) == "navPoint":
                    lbl = ""
                    src = ""
                    for child in np:
                        cl = local_tag(child.tag)
                        if cl == "navLabel":
                            lbl = re.sub(r"\s+", " ", "".join(child.itertext())).strip()
                        elif cl == "content":
                            src = urllib.parse.unquote(child.attrib.get("src", "")).split("#", 1)[0]
                    if lbl and src:
                        full = posixpath.normpath(posixpath.join(ncx_dir, src)) if ncx_dir else posixpath.normpath(src)
                        titles.setdefault(full, lbl)
        except ET.ParseError:
            pass
    return titles


def detect_epub_cover(zf: zipfile.ZipFile, opf: dict[str, Any]) -> dict[str, str] | None:
    """Detect cover image manifest item in EPUB 3, EPUB 2, or via filename fallback."""
    namelist = set(zf.namelist())
    manifest = opf.get("manifest", {})

    # 1. EPUB 3: properties="cover-image"
    for item in manifest.values():
        props = item.get("properties", "").split()
        if "cover-image" in props and item["full_path"] in namelist:
            return {
                "id": item["id"],
                "href": item["href"],
                "full_path": item["full_path"],
                "media_type": item["media_type"],
                "detection_source": "epub3_property",
            }

    # 2. EPUB 2: <meta name="cover" content="<id>"/>
    cmid = opf.get("cover_meta_id", "")
    if cmid and cmid in manifest:
        item = manifest[cmid]
        if item["media_type"].startswith("image/") and item["full_path"] in namelist:
            return {
                "id": item["id"],
                "href": item["href"],
                "full_path": item["full_path"],
                "media_type": item["media_type"],
                "detection_source": "epub2_meta",
            }

    # 3. Heuristic fallback: image item whose id or stem contains "cover"
    for item in manifest.values():
        if not item["media_type"].startswith("image/") or item["full_path"] not in namelist:
            continue
        stem = Path(item["href"]).stem.lower()
        if "cover" in item["id"].lower() or "cover" in stem:
            return {
                "id": item["id"],
                "href": item["href"],
                "full_path": item["full_path"],
                "media_type": item["media_type"],
                "detection_source": "heuristic_name",
            }
    return None


def _image_ext_from_media(media_type: str, fallback_path: str = "") -> str:
    mt = (media_type or "").lower()
    if mt == "image/png":
        return ".png"
    if mt in ("image/jpeg", "image/jpg"):
        return ".jpg"
    if mt == "image/webp":
        return ".webp"
    if mt == "image/gif":
        return ".gif"
    if mt == "image/svg+xml":
        return ".svg"
    ext = Path(fallback_path).suffix.lower()
    return ext if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg") else ".jpg"


def extract_epub_cover(epub_path: str | Path, out_dir: str | Path) -> dict[str, Any]:
    """Extract the original EPUB cover image to embed as-is in Mode B PDF/EPUB releases."""
    ep = Path(epub_path)
    if not ep.is_file():
        raise FileNotFoundError(f"Source EPUB not found: {ep}")
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(ep, "r") as zf:
        opf = _read_opf_info(zf)
        cover_info = detect_epub_cover(zf, opf)
        title = opf.get("title", "Untitled")
        author = opf.get("author", "")
        if not cover_info:
            return {
                "found": False,
                "source_epub": str(ep),
                "cover_path": "",
                "title": title,
                "author": author,
            }

        raw_bytes = zf.read(cover_info["full_path"])
        ext = _image_ext_from_media(cover_info["media_type"], cover_info["full_path"])
        dest = od / f"original_cover{ext}"
        dest.write_bytes(raw_bytes)

    return {
        "found": True,
        "source_epub": str(ep),
        "cover_path": str(dest),
        "archive_path": cover_info["full_path"],
        "media_type": cover_info["media_type"],
        "detection_source": cover_info["detection_source"],
        "title": title,
        "author": author,
    }


def _xhtml_to_plain_blocks(
    root: ET.Element,
    *,
    image_extractor: Any | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Extract clean readable paragraphs & complexity metrics from XHTML."""
    body = None
    for el in root.iter():
        if local_tag(el.tag) == "body":
            body = el
            break
    if body is None:
        return [], {"images": 0, "tables": 0, "footnotes": 0, "dialogue_turns": 0}

    images = 0
    tables = 0
    footnotes = 0
    for el in body.iter():
        lt = local_tag(el.tag)
        if lt in ("img", "image"):
            images += 1
        elif lt == "table":
            tables += 1
        etype = el.attrib.get(f"{{{EPUB_NS}}}type", "") or el.attrib.get("epub:type", "")
        if "noteref" in etype or "footnote" in etype:
            footnotes += 1
        elif lt == "sup" and any(local_tag(c.tag) == "a" for c in el):
            footnotes += 1

    blocks: list[str] = []
    dialogue_turns = 0

    def _walk(node: ET.Element) -> None:
        lt = local_tag(node.tag)
        if lt in ("script", "style", "code", "pre", "math", "noscript"):
            return
        if lt == "svg" and image_extractor is None:
            return
        if lt in ("img", "image") and image_extractor is not None:
            src = (
                node.attrib.get("src")
                or node.attrib.get(f"{{{XLINK_NS}}}href")
                or node.attrib.get("href")
                or ""
            ).strip()
            alt = re.sub(r"\s+", " ", node.attrib.get("alt", "")).strip() or "Illustration"
            if src:
                md_line = image_extractor(src, alt)
                if md_line:
                    blocks.append(md_line)
            return
        if lt in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "figcaption"):
            # Avoid duplicating nested block paragraphs inside blockquote
            has_child_block = any(local_tag(c.tag) in ("p", "blockquote", "ul", "ol", "h1", "h2", "h3") for c in node)
            if not has_child_block:
                if image_extractor is not None:
                    for img_el in node.iter():
                        if local_tag(img_el.tag) in ("img", "image"):
                            src = (
                                img_el.attrib.get("src")
                                or img_el.attrib.get(f"{{{XLINK_NS}}}href")
                                or img_el.attrib.get("href")
                                or ""
                            ).strip()
                            alt = re.sub(r"\s+", " ", img_el.attrib.get("alt", "")).strip() or "Illustration"
                            if src:
                                md_line = image_extractor(src, alt)
                                if md_line:
                                    blocks.append(md_line)
                txt = re.sub(r"\s+", " ", "".join(node.itertext())).strip()
                if txt:
                    if lt.startswith("h") and len(lt) == 2 and lt[1].isdigit():
                        blocks.append(f"{'#' * int(lt[1])} {txt}")
                    else:
                        blocks.append(txt)
                    if SRC_TURN_RE.match(txt):
                        nonlocal dialogue_turns
                        dialogue_turns += 1
                return
        for child in node:
            _walk(child)

    _walk(body)
    return blocks, {"images": images, "tables": tables, "footnotes": footnotes, "dialogue_turns": dialogue_turns}


def _suggest_sessions(chapters: list[dict[str, Any]], target_min: int = 2000, target_max: int = 3800) -> list[dict[str, Any]]:
    sessions: list[dict[str, Any]] = []
    cur_indices: list[int] = []
    cur_words = 0
    cur_title = ""
    for ch in chapters:
        if ch["kind"] != "content" or ch["word_count"] == 0:
            continue
        if not cur_indices:
            cur_indices = [ch["index"]]
            cur_words = ch["word_count"]
            cur_title = ch["title"]
            if cur_words >= target_min:
                sessions.append({"session": len(sessions) + 1, "chapters": cur_indices, "title": cur_title, "word_count": cur_words})
                cur_indices = []
                cur_words = 0
                cur_title = ""
        elif cur_words + ch["word_count"] <= target_max:
            cur_indices.append(ch["index"])
            cur_words += ch["word_count"]
        else:
            sessions.append({"session": len(sessions) + 1, "chapters": cur_indices, "title": cur_title, "word_count": cur_words})
            cur_indices = [ch["index"]]
            cur_words = ch["word_count"]
            cur_title = ch["title"]
    if cur_indices:
        sessions.append({"session": len(sessions) + 1, "chapters": cur_indices, "title": cur_title, "word_count": cur_words})
    return sessions


def _inspect_markdown_or_txt(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    sections = re.split(r"(?=^#{1,2}\s+\S)", raw, flags=re.MULTILINE)
    chapters: list[dict[str, Any]] = []
    chapter_texts: list[tuple[int, str]] = []
    total_words = 0
    total_turns = 0
    for idx, sec in enumerate(sections):
        s = sec.strip()
        if not s:
            continue
        first = s.splitlines()[0].strip()
        title = re.sub(r"^#+\s*", "", first) if first.startswith("#") else f"Section {idx + 1}"
        wc = len(re.findall(r"\S+", s))
        turns = sum(1 for ln in s.splitlines() if SRC_TURN_RE.match(ln.strip()))
        total_words += wc
        total_turns += turns
        ch_idx = len(chapters)
        chapter_texts.append((ch_idx, s))
        chapters.append({
            "index": ch_idx,
            "title": title,
            "locator": str(path),
            "word_count": wc,
            "images": len(re.findall(r"!\[[^\]]*\]\([^)]+\)", s)),
            "tables": 1 if "\n|---" in s or "\n| :---" in s else 0,
            "footnotes": 0,
            "dialogue_turns": turns,
            "kind": "content",
        })
    return {
        "source_path": str(path),
        "source_format": path.suffix.lstrip(".").lower() or "txt",
        "title": chapters[0]["title"] if chapters else path.stem,
        "author": "",
        "language": "en",
        "has_cover": False,
        "cover_href": "",
        "total_entries": len(chapters),
        "total_words": total_words,
        "metrics": {"images": sum(c["images"] for c in chapters), "tables": sum(c["tables"] for c in chapters), "footnotes": 0, "dialogue_turns": total_turns},
        "recommended_mode": "mode_b",
        "routing_reason": "Markdown/TXT manuscript routes cleanly to Mode B (Print-Grade PDF + Clean EPUB 3).",
        "recurring_proper_nouns": extract_recurring_proper_nouns(chapter_texts),
        "chapters": chapters,
        "suggested_sessions": _suggest_sessions(chapters),
    }


def inspect_book(source_path: str | Path) -> dict[str, Any]:
    """Inspect EPUB 2/3 or Markdown/TXT structure and recommend Mode A / Mode B / Both."""
    p = Path(source_path)
    if not p.is_file():
        raise FileNotFoundError(f"Source file not found: {p}")
    if p.suffix.lower() in (".md", ".markdown", ".txt"):
        return _inspect_markdown_or_txt(p)

    with zipfile.ZipFile(p, "r") as zf:
        opf = _read_opf_info(zf)
        cover_info = detect_epub_cover(zf, opf)
        toc_titles = _extract_toc_titles(zf, opf)
        namelist = set(zf.namelist())
        chapters: list[dict[str, Any]] = []
        chapter_texts: list[tuple[int, str]] = []
        tot_words = tot_images = tot_tables = tot_footnotes = tot_turns = 0

        for idx, sid in enumerate(opf["spine_ids"]):
            item = opf["manifest"].get(sid)
            if not item:
                continue
            fpath = item["full_path"]
            if fpath not in namelist:
                continue
            try:
                root = parse_xml_bytes(zf.read(fpath))
            except ET.ParseError:
                continue
            blocks, m = _xhtml_to_plain_blocks(root)
            wc = sum(len(re.findall(r"\S+", b)) for b in blocks)
            title = toc_titles.get(fpath, "")
            if not title:
                for b in blocks[:3]:
                    if b.startswith("#"):
                        title = re.sub(r"^#+\s*", "", b).strip()
                        break
            if not title:
                title = Path(fpath).stem
            if wc < 20 and m["images"] > 0:
                kind = "image_only"
            elif BOILERPLATE_TITLE_RE.match(title.strip()):
                kind = "boilerplate"
            elif wc == 0:
                kind = "empty"
            else:
                kind = "content"
            tot_words += wc
            if kind == "content":
                tot_images += m["images"]
                tot_tables += m["tables"]
                tot_footnotes += m["footnotes"]
                tot_turns += m["dialogue_turns"]
                chapter_texts.append((idx, "\n\n".join(blocks)))
            chapters.append({
                "index": idx,
                "spine_id": sid,
                "title": title,
                "locator": fpath,
                "word_count": wc,
                "images": m["images"],
                "tables": m["tables"],
                "footnotes": m["footnotes"],
                "dialogue_turns": m["dialogue_turns"],
                "kind": kind,
            })

    complex_layout = (tot_images >= 3) or (tot_tables >= 1) or (tot_footnotes >= 3)
    if complex_layout:
        rec_mode = "both"
        reason = (
            f"EPUB contains rich elements ({tot_images} content images, {tot_tables} tables, {tot_footnotes} footnotes); "
            "recommend Mode A (Lossless Original-XHTML Splice) to preserve layout, optionally paired with Mode B PDF."
        )
    else:
        rec_mode = "mode_b"
        reason = (
            f"Clean prose/dialogue EPUB ({tot_turns} dialogue turns, minimal non-text layout); "
            "recommend Mode B (Print-Grade Pyan So PDF + Clean Reflowable EPUB 3)."
        )

    return {
        "source_path": str(p),
        "source_format": f"epub-{opf['opf_version']}",
        "opf_path": opf["opf_path"],
        "title": opf["title"],
        "author": opf["author"],
        "language": opf["language"],
        "has_cover": bool(cover_info),
        "cover_href": cover_info["full_path"] if cover_info else "",
        "total_entries": len(chapters),
        "total_words": tot_words,
        "metrics": {
            "images": tot_images,
            "tables": tot_tables,
            "footnotes": tot_footnotes,
            "dialogue_turns": tot_turns,
        },
        "recommended_mode": rec_mode,
        "routing_reason": reason,
        "recurring_proper_nouns": extract_recurring_proper_nouns(chapter_texts),
        "chapters": chapters,
        "suggested_sessions": _suggest_sessions(chapters),
    }


def extract_session_packet(
    source_path: str | Path,
    *,
    chapters: list[int] | None = None,
    title: str = "Session",
    voice_bible_path: str | Path | None = None,
    glossary_path: str | Path | None = None,
    source_out: str | Path | None = None,
    packet_out: str | Path | None = None,
    extract_images_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Bundle selected chapters + Voice Bible + active typed glossary into a Mode B packet."""
    p = Path(source_path)
    chunks: list[str] = []
    extracted_images: list[str] = []
    if p.suffix.lower() in (".md", ".markdown", ".txt"):
        raw = p.read_text(encoding="utf-8")
        sections = [s.strip() for s in re.split(r"(?=^#{1,2}\s+\S)", raw, flags=re.MULTILINE) if s.strip()]
        chosen = chapters if chapters is not None else list(range(len(sections)))
        for idx in chosen:
            if 0 <= idx < len(sections):
                chunks.append(sections[idx])
    else:
        img_dir: Path | None = None
        rel_base: Path | None = None
        if extract_images_dir:
            img_dir = Path(extract_images_dir).resolve()
            rel_base = img_dir.parent
        elif source_out:
            so_res = Path(source_out).resolve()
            if so_res.parent.name == "packets":
                book_root = so_res.parent.parent
                img_dir = book_root / "assets" / "figures"
                rel_base = book_root

        seen_imgs: dict[str, str] = {}
        with zipfile.ZipFile(p, "r") as zf:
            opf = _read_opf_info(zf)
            namelist = set(zf.namelist())
            chosen = chapters if chapters is not None else list(range(len(opf["spine_ids"])))
            for idx in chosen:
                if not (0 <= idx < len(opf["spine_ids"])):
                    continue
                sid = opf["spine_ids"][idx]
                item = opf["manifest"].get(sid)
                if not item or item["full_path"] not in namelist:
                    continue
                xhtml_path = item["full_path"]
                xhtml_dir = posixpath.dirname(xhtml_path)

                def _make_extractor(cur_dir: str, cur_idx: int):
                    if img_dir is None:
                        return None

                    def _extract(src: str, alt: str) -> str:
                        if src.startswith(("http://", "https://", "data:")):
                            return ""
                        clean_src = urllib.parse.unquote(src.split("#", 1)[0])
                        arc = posixpath.normpath(posixpath.join(cur_dir, clean_src)) if cur_dir else posixpath.normpath(clean_src)
                        if arc not in namelist:
                            return ""
                        if arc not in seen_imgs:
                            img_dir.mkdir(parents=True, exist_ok=True)
                            raw_name = Path(arc).name
                            safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(raw_name).stem).strip("_") or f"fig_{len(seen_imgs)+1:02d}"
                            ext = Path(raw_name).suffix.lower() or ".png"
                            out_name = f"{cur_idx:02d}_{len(seen_imgs)+1:02d}_{safe_stem}{ext}"
                            dest = img_dir / out_name
                            dest.write_bytes(zf.read(arc))
                            extracted_images.append(str(dest))
                            if rel_base is not None:
                                seen_imgs[arc] = dest.relative_to(rel_base).as_posix()
                            else:
                                seen_imgs[arc] = str(dest)
                        safe_alt = alt.replace("[", "").replace("]", "")
                        return f"![{safe_alt}]({seen_imgs[arc]})"

                    return _extract

                root = parse_xml_bytes(zf.read(xhtml_path))
                blocks, _ = _xhtml_to_plain_blocks(root, image_extractor=_make_extractor(xhtml_dir, idx))
                if blocks:
                    chunks.append("\n\n".join(blocks))

    src_text = f"# {title}\n\n" + "\n\n---\n\n".join(chunks) + "\n"
    if source_out:
        sp = Path(source_out)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(src_text, encoding="utf-8")

    vb_text = ""
    if voice_bible_path and Path(voice_bible_path).is_file():
        vb_text = Path(voice_bible_path).read_text(encoding="utf-8").strip()
    entries = load_glossary(glossary_path)
    active_entries = slice_active_glossary(entries, src_text)

    packet = (
        f"# Translation Packet — {title}\n\n"
        "## Locked Voice Bible\n\n"
        f"{vb_text or '_No voice_bible.md provided._'}\n\n"
        "## Active Glossary (Typed Rules)\n\n"
        f"{format_glossary_markdown(active_entries)}\n"
        "## Source Text (Translate 100% Faithfully — Zero Omissions)\n\n"
        f"{src_text}"
    )
    if packet_out:
        pp = Path(packet_out)
        pp.parent.mkdir(parents=True, exist_ok=True)
        pp.write_text(packet, encoding="utf-8")

    return {
        "title": title,
        "chapters": chapters,
        "source_words": len(re.findall(r"\S+", src_text)),
        "source_sha256": sha256_text(src_text),
        "active_glossary_count": len(active_entries),
        "extracted_images": extracted_images,
        "source_out": str(source_out) if source_out else "",
        "packet_out": str(packet_out) if packet_out else "",
    }


# ---------------------------------------------------------------------------
# Mode A: Lossless XHTML DOM Segment Extraction
# ---------------------------------------------------------------------------

def _is_atomic_inline(elem: ET.Element) -> bool:
    lt = local_tag(elem.tag)
    if lt in VOID_ATOMIC_TAGS:
        return True
    etype = elem.attrib.get(f"{{{EPUB_NS}}}type", "") or elem.attrib.get("epub:type", "")
    if "noteref" in etype:
        return True
    # Pure footnote marker <sup><a ...>1</a></sup>
    if lt == "sup":
        txt = "".join(elem.itertext()).strip()
        if re.fullmatch(r"[\[\]()*\d†‡]+", txt):
            return True
    # Empty anchor/span target
    if not (elem.text or "").strip() and len(elem) == 0:
        return True
    return False


def _serialize_inline_node(
    elem: ET.Element,
    counter: list[int],
    inline_map: dict[str, dict[str, Any]],
) -> str:
    if _is_atomic_inline(elem):
        key = str(counter[0])
        counter[0] += 1
        saved_tail = elem.tail
        elem.tail = None
        raw_xml = ET.tostring(elem, encoding="unicode")
        elem.tail = saved_tail
        inline_map[key] = {"kind": "void", "xml": raw_xml}
        return f"[[void:{key}]]"

    key = str(counter[0])
    counter[0] += 1
    inline_map[key] = {
        "kind": "wrap",
        "tag": elem.tag,
        "attrib": dict(elem.attrib),
    }
    inner_parts: list[str] = []
    if elem.text:
        inner_parts.append(elem.text)
    for child in elem:
        inner_parts.append(_serialize_inline_node(child, counter, inline_map))
        if child.tail:
            inner_parts.append(child.tail)
    return f"[[t:{key}]]{''.join(inner_parts)}[[/t:{key}]]"


def serialize_block_element(elem: ET.Element) -> tuple[str, dict[str, dict[str, Any]]]:
    """Serialize a leaf XHTML element into plain text + inline placeholder manifest."""
    counter = [0]
    inline_map: dict[str, dict[str, Any]] = {}
    parts: list[str] = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        parts.append(_serialize_inline_node(child, counter, inline_map))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts), inline_map


def _has_child_block(elem: ET.Element) -> bool:
    for child in elem:
        if local_tag(child.tag) in BLOCK_TAGS or local_tag(child.tag) in ("div", "ul", "ol", "table", "section", "article"):
            return True
    return False


def iter_translatable_elements(root: ET.Element) -> list[tuple[str, ET.Element]]:
    """Deterministically collect (dom_path, element) pairs for translatable leaf blocks."""
    collected: list[tuple[str, ET.Element]] = []

    def _walk(node: ET.Element, path: str) -> None:
        lt = local_tag(node.tag)
        if lt in SKIP_TAGS:
            return
        if lt == "title" and "/head" in path:
            if (node.text or "").strip():
                collected.append((path, node))
            return
        if lt in BLOCK_TAGS and not _has_child_block(node):
            plain = "".join(node.itertext()).strip()
            if plain:
                collected.append((path, node))
            return
        if lt == "div" and not _has_child_block(node):
            plain = "".join(node.itertext()).strip()
            if plain:
                collected.append((path, node))
            return
        for idx, child in enumerate(node):
            _walk(child, f"{path}/{idx}:{local_tag(child.tag)}")

    _walk(root, local_tag(root.tag))
    return collected


def extract_epub_segments(
    epub_path: str | Path,
    out_dir: str | Path,
    *,
    spine_indices: list[int] | None = None,
) -> dict[str, Any]:
    """Extract lossless XHTML DOM segment JSONs (`segments/<NNN>_<slug>.source.json`)."""
    ep = Path(epub_path)
    od = Path(out_dir)
    od.mkdir(parents=True, exist_ok=True)
    written: list[dict[str, Any]] = []

    with zipfile.ZipFile(ep, "r") as zf:
        opf = _read_opf_info(zf)
        namelist = set(zf.namelist())
        chosen = spine_indices if spine_indices is not None else list(range(len(opf["spine_ids"])))
        for idx in chosen:
            if not (0 <= idx < len(opf["spine_ids"])):
                continue
            sid = opf["spine_ids"][idx]
            item = opf["manifest"].get(sid)
            if not item or item["full_path"] not in namelist:
                continue
            fpath = item["full_path"]
            root = parse_xml_bytes(zf.read(fpath))
            nodes = iter_translatable_elements(root)
            segs: list[dict[str, Any]] = []
            for s_idx, (dom_path, el) in enumerate(nodes):
                txt, imap = serialize_block_element(el)
                if not txt.strip():
                    continue
                segs.append({
                    "id": f"seg_{s_idx:04d}",
                    "dom_path": dom_path,
                    "tag": local_tag(el.tag),
                    "text": txt,
                    "inline_map": imap,
                })
            if not segs:
                continue
            slug = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(fpath).stem).strip("_") or sid
            out_file = od / f"{idx:03d}_{slug}.source.json"
            payload = {
                "schema_version": 1,
                "source_epub": str(ep),
                "spine_index": idx,
                "spine_id": sid,
                "archive_path": fpath,
                "segments": segs,
            }
            out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            written.append({
                "spine_index": idx,
                "archive_path": fpath,
                "segment_count": len(segs),
                "source_json": str(out_file),
            })

    return {
        "source_epub": str(ep),
        "out_dir": str(od),
        "files_extracted": len(written),
        "total_segments": sum(w["segment_count"] for w in written),
        "files": written,
    }
