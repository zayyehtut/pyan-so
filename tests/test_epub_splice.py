"""Unit tests for Mode A dual ingestion and lossless XHTML EPUB splicing (EPUB 2 & EPUB 3)."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.epub_splicer import SpliceValidationError, splice_epub, validate_epub_archive
from core.ingest import extract_epub_segments, inspect_book

# 1x1 transparent PNG
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _write_synthetic_epub3(path: Path) -> None:
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
    opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="uid">urn:uuid:test-epub3</dc:identifier>
    <dc:title>Illustrated Philosophy &amp; Ethics</dc:title>
    <dc:creator>Ada &amp; Grace</dc:creator>
    <dc:language>en</dc:language>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="img1" href="images/fig1.png" media-type="image/png"/>
    <item id="img2" href="images/fig2.png" media-type="image/png"/>
    <item id="img3" href="images/fig3.png" media-type="image/png"/>
  </manifest>
  <spine><itemref idref="ch1"/></spine>
</package>"""
    nav = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Contents</title></head>
<body><nav epub:type="toc"><ol><li><a href="ch1.xhtml">Chapter One</a></li></ol></nav></body>
</html>"""
    ch1 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Chapter One</title></head>
<body>
  <h1>Chapter One</h1>
  <p>Life &mdash; is <em>deeply</em> connected<a epub:type="noteref" href="#fn1">1</a>&nbsp;to others across families, friendships, communities, and the quiet choices we make every single day together.</p>
  <figure><img src="images/fig1.png" alt="Diagram 1"/><figcaption>Figure 1 caption.</figcaption></figure>
  <img src="images/fig2.png" alt="Diagram 2"/>
  <img src="images/fig3.png" alt="Diagram 3"/>
  <table><tr><th>Term</th><th>Idea</th></tr><tr><td>Hope</td><td>Future</td></tr></table>
  <aside id="fn1" epub:type="footnote"><p>Footnote explanation text.</p></aside>
</body>
</html>"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container.encode("utf-8"))
        zf.writestr("OEBPS/content.opf", opf.encode("utf-8"))
        zf.writestr("OEBPS/nav.xhtml", nav.encode("utf-8"))
        zf.writestr("OEBPS/ch1.xhtml", ch1.encode("utf-8"))
        for i in (1, 2, 3):
            zf.writestr(f"OEBPS/images/fig{i}.png", PNG_1X1)


def _write_synthetic_epub2(path: Path) -> None:
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
    opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="uid">urn:uuid:test-epub2</dc:identifier>
    <dc:title>Simple Dialogue</dc:title>
    <dc:creator>Author One</dc:creator>
    <dc:language>en</dc:language>
  </metadata>
  <manifest>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
    <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine toc="ncx"><itemref idref="ch1"/></spine>
</package>"""
    ncx = """<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head><meta name="dtb:uid" content="urn:uuid:test-epub2"/></head>
  <docTitle><text>Simple Dialogue</text></docTitle>
  <navMap><navPoint id="n1" playOrder="1"><navLabel><text>Night One</text></navLabel><content src="ch1.xhtml"/></navPoint></navMap>
</ncx>"""
    ch1 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Night One</title></head>
<body><p>YOUTH: Wait a second!</p><p>PHILOSOPHER: Yes, what is it?</p></body></html>"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container.encode("utf-8"))
        zf.writestr("content.opf", opf.encode("utf-8"))
        zf.writestr("toc.ncx", ncx.encode("utf-8"))
        zf.writestr("ch1.xhtml", ch1.encode("utf-8"))


class TestEpubSplice(unittest.TestCase):
    def test_epub3_roundtrip_preserves_images_table_footnote_and_entities(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "in.epub"
            sdir = Path(td) / "segments"
            out_ep = Path(td) / "out.epub"
            _write_synthetic_epub3(ep)

            info = inspect_book(ep)
            self.assertEqual(info["recommended_mode"], "both")
            self.assertEqual(info["metrics"]["images"], 3)
            self.assertEqual(info["metrics"]["tables"], 1)
            self.assertGreaterEqual(info["metrics"]["footnotes"], 1)

            ext = extract_epub_segments(ep, sdir)
            self.assertEqual(ext["files_extracted"], 1)
            src_json = Path(ext["files"][0]["source_json"])
            sdata = json.loads(src_json.read_text(encoding="utf-8"))
            my_segs = []
            for s in sdata["segments"]:
                txt = s["text"]
                if "connected" in txt:
                    # Keep [[t:0]]...[[/t:0]] and [[void:1]] exactly
                    my_txt = txt.replace("Life", "ဘဝ").replace("deeply", "နက်နက်ရှိုင်းရှိုင်း").replace("connected", "ဆက်စပ်နေတယ်").replace("to others.", "သူများတွေနဲ့။")
                else:
                    my_txt = f"မြန်မာ ({s['tag']}): {txt}"
                my_segs.append({"id": s["id"], "burmese": my_txt})
            my_json = Path(str(src_json).replace(".source.json", ".my.json"))
            my_json.write_text(json.dumps({"segments": my_segs}, ensure_ascii=False), encoding="utf-8")

            res = splice_epub(ep, sdir, out_ep, title_my="ပုံပြဒဿန", toc_translations={"Chapter One": "အခန်း (၁)"}, genre="philosophy")
            self.assertTrue(res["validation"]["valid"])
            self.assertEqual(res["spliced_files"], 1)

            with zipfile.ZipFile(out_ep, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("OEBPS/images/fig1.png", names)
                self.assertIn("OEBPS/images/fig2.png", names)
                self.assertIn("OEBPS/images/fig3.png", names)
                self.assertIn("OEBPS/styles/pyan-so-my.css", names)
                ch1_xml = zf.read("OEBPS/ch1.xhtml").decode("utf-8")
                self.assertIn("နက်နက်ရှိုင်းရှိုင်း", ch1_xml)
                self.assertIn("<table", ch1_xml)
                self.assertIn('href="#fn1"', ch1_xml)
                self.assertIn("pyan-so-my.css", ch1_xml)
                opf_xml = zf.read("OEBPS/content.opf").decode("utf-8")
                self.assertIn("<dc:language>my</dc:language>", opf_xml)
                self.assertIn("ပုံပြဒဿန", opf_xml)
                nav_xml = zf.read("OEBPS/nav.xhtml").decode("utf-8")
                self.assertIn("အခန်း (၁)", nav_xml)
            validate_epub_archive(out_ep)

    def test_corrupted_placeholder_rejected_before_splice(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "in.epub"
            sdir = Path(td) / "segments"
            out_ep = Path(td) / "out.epub"
            _write_synthetic_epub3(ep)
            ext = extract_epub_segments(ep, sdir)
            src_json = Path(ext["files"][0]["source_json"])
            sdata = json.loads(src_json.read_text(encoding="utf-8"))
            my_segs = [{"id": s["id"], "burmese": "အားလုံးဖျက်လိုက်ပြီ။"} for s in sdata["segments"]]
            Path(str(src_json).replace(".source.json", ".my.json")).write_text(
                json.dumps({"segments": my_segs}, ensure_ascii=False), encoding="utf-8"
            )
            with self.assertRaises(SpliceValidationError):
                splice_epub(ep, sdir, out_ep)

    def test_epub2_dialogue_routing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "d.epub"
            _write_synthetic_epub2(ep)
            info = inspect_book(ep)
            self.assertEqual(info["recommended_mode"], "mode_b")
            self.assertEqual(info["metrics"]["dialogue_turns"], 2)
            self.assertEqual(info["chapters"][0]["title"], "Night One")


if __name__ == "__main__":
    unittest.main()
