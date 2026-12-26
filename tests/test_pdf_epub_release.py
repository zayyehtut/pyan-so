"""Unit tests for Mode B Pyan So print-grade PDF (2-pass Myanmar TOC) & Clean EPUB 3 releases."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.env import check_environment
from core.epub_splicer import validate_epub_archive
from core.pdf_binder import bind_release
from core.yaml_io import dumps_yaml


class TestPdfEpubRelease(unittest.TestCase):
    def test_bind_release_escapes_ampersand_sanitizes_and_builds_both(self) -> None:
        env = check_environment()
        if not env["ready_for_mode_b"]:
            self.skipTest("WeasyPrint or Myanmar fonts unavailable")

        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "sample-book"
            tdir = bdir / "translated"
            tdir.mkdir(parents=True)

            s1 = tdir / "session_01_my.md"
            s1.write_text(
                "# အခန်း ၁\n\n"
                "⏱ ခန့်မှန်းဖတ်ချိန်: ~၃ မိနစ်\n\n"
                "## ပထမဆုံး တွေ့ဆုံခြင်း\n\n"
                "*ညနေခင်းနေရောင်က ပြတင်းပေါက်ကနေ ဖြတ်ဝင်နေတယ်။*\n\n"
                "**လူငယ်** — ဆရာ၊ လူတွေဟာ တကယ်ပဲ ပြောင်းလဲနိုင်လား။\n\n"
                "**ဒဿနပညာရှင်** — ပြောင်းလဲနိုင်တာပေါ့။ အရေးကြီးတာက အခုပစ္စုပ္ပန်ကို ရွေးချယ်ရဲဖို့ပါပဲ။\n\n"
                "### အခန်းအနှစ်ချုပ်\n\n"
                "- ဤစာသားသည် စာအုပ်ထဲသို့ မပါဝင်ရပါ။\n",
                encoding="utf-8",
            )
            cfg = {
                "schema_version": 1,
                "book": {
                    "title_my": "သတ္တိနှင့် လွတ်လပ်ခြင်း",
                    "subtitle_my": "ကိုယ့်ဘဝကိုယ် ရွေးချယ်နည်း",
                    "title_en": "Courage & Freedom",
                    "author_my": "အေ နှင့် ဘီ",
                    "author_en": "Author A & Author B",
                    "kicker_my": "ဒဿနနှင့် စိတ်ပညာ",
                    "edition_label_my": "မြန်မာဘာသာပြန်",
                    "genre": "psychology",
                    "primary_speakers": ["ဒဿနပညာရှင်"],
                },
                "theme": {
                    "paper": "cream",
                    "accent": "psychology",
                    "imprint_colophon": True,
                    "page_size": "5.5in 8.5in",
                },
                "cover": {"background_image": "", "overlay_mode": "auto_pil"},
                "parts": [
                    {
                        "slug": "night_01",
                        "kind": "chapter",
                        "label": "ပထမည",
                        "theme": "အစပြုခြင်း",
                        "motif": "勇気",
                        "mode": "dialogue",
                        "files": ["translated/session_01_my.md"],
                    }
                ],
            }
            cfg_path = bdir / "release_config.yaml"
            cfg_path.write_text(dumps_yaml(cfg), encoding="utf-8")

            res = bind_release(cfg_path, build_pdf=True, build_epub=True, render_qa=True)
            self.assertIsNotNone(res["pdf"])
            self.assertTrue(Path(res["pdf"]["path"]).is_file())
            self.assertGreater(res["pdf"]["bytes"], 10000)
            self.assertGreaterEqual(res["pdf"]["pages"], 6)
            self.assertTrue(res["qa_pngs"])

            epub_path = Path(res["epub"]["path"] if "path" in res["epub"] else res["epub"]["output_epub"])
            self.assertTrue(epub_path.is_file())
            validate_epub_archive(epub_path)
            with zipfile.ZipFile(epub_path, "r") as zf:
                opf = zf.read("OEBPS/content.opf").decode("utf-8")
                css = zf.read("OEBPS/styles/book.css").decode("utf-8")
                ch = zf.read("OEBPS/night_01.xhtml").decode("utf-8")
                titlepage = zf.read("OEBPS/titlepage.xhtml").decode("utf-8")
                self.assertIn("Courage &amp; Freedom", opf)
                self.assertIn('<dc:creator id="c1">Author A</dc:creator>', opf)
                self.assertIn('<dc:creator id="c2">Author B</dc:creator>', opf)
                self.assertIn("AUTHOR A &amp; AUTHOR B", titlepage)
                self.assertIn("prefers-color-scheme: dark", css)
                self.assertIn("#F9F6F0", css)
                self.assertNotIn("အခန်းအနှစ်ချုပ်", ch)
                self.assertNotIn("ခန့်မှန်းဖတ်ချိန်", ch)
                self.assertIn("ပြောင်းလဲနိုင်တာပေါ့", ch)

    def test_inline_diagram_and_bullet_list_in_pdf_and_epub(self) -> None:
        import base64
        env = check_environment()
        if not env["ready_for_mode_b"]:
            self.skipTest("WeasyPrint or Myanmar fonts unavailable")
        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "diag-book"
            tdir = bdir / "translated"
            adir = bdir / "assets" / "diagrams"
            tdir.mkdir(parents=True)
            adir.mkdir(parents=True)
            (adir / "fig_01.png").write_bytes(png_bytes)

            (tdir / "ch_01_my.md").write_text(
                "# အခန်း ၁\n\n"
                "## ပုံနှင့် စာရင်း\n\n"
                "![Funnel Diagram](assets/diagrams/fig_01.png)\n\n"
                "- ပထမအချက်\n"
                "- ဒုတိယအချက်\n",
                encoding="utf-8",
            )
            cfg_path = bdir / "release_config.yaml"
            cfg_path.write_text(dumps_yaml({
                "schema_version": 1,
                "book": {"title_my": "ပုံပြစာအုပ်", "title_en": "Diagram Book", "genre": "business"},
                "theme": {"paper": "cream", "accent": "business", "imprint_colophon": True, "page_size": "5.5in 8.5in"},
                "cover": {"background_image": ""},
                "parts": [{"slug": "ch_01", "kind": "chapter", "label": "အခန်း (၁)", "theme": "ပုံ", "mode": "essay", "files": ["translated/ch_01_my.md"]}],
            }), encoding="utf-8")
            res = bind_release(cfg_path, build_pdf=True, build_epub=True, render_qa=False)
            self.assertTrue(Path(res["pdf"]["path"]).is_file())
            epub_path = Path(res["epub"]["output_epub"])
            validate_epub_archive(epub_path)
            with zipfile.ZipFile(epub_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("OEBPS/images/diagrams/01_fig_01.png", names)
                ch_xml = zf.read("OEBPS/ch_01.xhtml").decode("utf-8")
                self.assertIn('src="images/diagrams/01_fig_01.png"', ch_xml)
                self.assertNotIn("data-epub-src", ch_xml)
                self.assertIn("<li>ပထမအချက်</li>", ch_xml)

    def test_rich_markdown_and_epub_figure_extraction(self) -> None:
        import base64
        from core.ingest import extract_session_packet

        env = check_environment()
        if not env["ready_for_mode_b"]:
            self.skipTest("WeasyPrint or Myanmar fonts unavailable")

        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "rich-book"
            pdir = bdir / "packets"
            tdir = bdir / "translated"
            pdir.mkdir(parents=True)
            tdir.mkdir(parents=True)

            # Build minimal EPUB with an embedded diagram
            ep_path = Path(td) / "fig_src.epub"
            opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="u">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="u">urn:uuid:fig1</dc:identifier><dc:title>Fig Book</dc:title><dc:language>en</dc:language></metadata>
  <manifest>
    <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="img1" href="images/chart.png" media-type="image/png"/>
  </manifest>
  <spine><itemref idref="ch1"/></spine>
</package>"""
            ch1 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Ch1</title></head>
<body><h1>Chapter 1</h1><p>Before chart.</p><p><img src="images/chart.png" alt="Growth Chart"/></p></body></html>"""
            container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
            with zipfile.ZipFile(ep_path, "w") as zf:
                zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
                zf.writestr("META-INF/container.xml", container)
                zf.writestr("OEBPS/content.opf", opf)
                zf.writestr("OEBPS/ch1.xhtml", ch1)
                zf.writestr("OEBPS/images/chart.png", png_bytes)

            pkt = extract_session_packet(
                ep_path,
                chapters=[0],
                title="Session 1",
                source_out=pdir / "session_01_source.md",
                packet_out=pdir / "session_01_packet.md",
            )
            self.assertEqual(len(pkt["extracted_images"]), 1)
            src_md = (pdir / "session_01_source.md").read_text(encoding="utf-8")
            self.assertIn("![Growth Chart](assets/figures/", src_md)
            fig_rel = src_md.split("![Growth Chart](")[1].split(")")[0]

            (tdir / "session_01_my.md").write_text(
                "# အခန်း ၁\n\n"
                "## အတွေးအမြင် နှိုင်းယှဉ်ချက်\n\n"
                "> အရေးကြီးဆုံး အချက်မှာ မိမိ၏ လုပ်ဆောင်မှုကို ရွေးချယ်ရဲခြင်း ဖြစ်သည်။\n\n"
                "1. ပထမ အဆင့်\n"
                "2. ဒုတိယ အဆင့်\n\n"
                "* * *\n\n"
                "| ခေါင်းစဉ် | အဓိပ္ပာယ် |\n"
                "| :--- | :--- |\n"
                "| သတ္တိ | ရွေးချယ်ရဲခြင်း |\n\n"
                f"![Growth Chart]({fig_rel})\n",
                encoding="utf-8",
            )
            cfg_path = bdir / "release_config.yaml"
            cfg_path.write_text(dumps_yaml({
                "schema_version": 1,
                "book": {"title_my": "စာအုပ်အစုံ", "title_en": "Rich Book", "genre": "philosophy"},
                "theme": {"paper": "cream", "accent": "philosophy", "page_size": "5.5in 8.5in"},
                "cover": {"background_image": ""},
                "parts": [{"slug": "s1", "kind": "chapter", "label": "အခန်း (၁)", "theme": "စမ်းသပ်ချက်", "mode": "essay", "files": ["translated/session_01_my.md"]}],
            }), encoding="utf-8")

            res = bind_release(cfg_path, build_pdf=True, build_epub=True, render_qa=False)
            self.assertTrue(Path(res["pdf"]["path"]).is_file())
            self.assertTrue(Path(res["cover_png"]).is_file())
            epub_path = Path(res["epub"]["output_epub"])
            validate_epub_archive(epub_path)
            with zipfile.ZipFile(epub_path, "r") as zf:
                ch_xml = zf.read("OEBPS/s1.xhtml").decode("utf-8")
                self.assertIn('<blockquote class="md-quote">', ch_xml)
                self.assertIn('<ol class="md-ol">', ch_xml)
                self.assertIn('<hr class="scene-break"/>', ch_xml)
                self.assertIn('<table class="md-table">', ch_xml)
                self.assertIn("<th>ခေါင်းစဉ်</th>", ch_xml)
                self.assertIn("<td>သတ္တိ</td>", ch_xml)
                self.assertIn('images/diagrams/', ch_xml)

    def test_proper_noun_sweep_afterword_preamble_and_latin_scaling(self) -> None:
        from core.ingest import inspect_book

        env = check_environment()
        if not env["ready_for_mode_b"]:
            self.skipTest("WeasyPrint or Myanmar fonts unavailable")

        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "v12-book"
            tdir = bdir / "translated"
            tdir.mkdir(parents=True)

            # Multi-chapter EPUB for proper-noun sweep
            ep_path = Path(td) / "pn.epub"
            opf = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="u">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="u">urn:uuid:pn1</dc:identifier><dc:title>PN Book</dc:title><dc:language>en</dc:language></metadata>
  <manifest>
    <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="ch2" href="ch2.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine><itemref idref="ch1"/><itemref idref="ch2"/></spine>
</package>"""
            ch1 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter One</title></head>
<body><h1>Chapter One</h1><p>In Rangoon we spoke with Daniel Kahneman about Prospect Theory every morning.</p></body></html>"""
            ch2 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter Two</title></head>
<body><h1>Chapter Two</h1><p>Years later Daniel Kahneman revisited Rangoon and revised Prospect Theory.</p></body></html>"""
            container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
            with zipfile.ZipFile(ep_path, "w") as zf:
                zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
                zf.writestr("META-INF/container.xml", container)
                zf.writestr("OEBPS/content.opf", opf)
                zf.writestr("OEBPS/ch1.xhtml", ch1)
                zf.writestr("OEBPS/ch2.xhtml", ch2)

            info = inspect_book(ep_path)
            found_terms = {x["term"] for x in info["recurring_proper_nouns"]}
            self.assertIn("Daniel Kahneman", found_terms)
            self.assertIn("Rangoon", found_terms)

            # Afterword with leading `# Title` (NO `##`) + mixed inline Latin
            (tdir / "afterword_my.md").write_text(
                "# နောက်ဆက်တွဲ လမ်းညွှန်\n\n"
                "ဒီစာအုပ်ထဲမှာ Marketing Strategy နဲ့ Positioning အယူအဆတွေကို ရှင်းပြထားပါတယ်။\n\n"
                "- ပထမအချက်: Prospect Theory\n"
                "- ဒုတိယအချက်: Compound Interest\n",
                encoding="utf-8",
            )
            cfg_path = bdir / "release_config.yaml"
            cfg_path.write_text(dumps_yaml({
                "schema_version": 1,
                "book": {"title_my": "စာအုပ်အသစ်", "title_en": "V12 Test", "genre": "business"},
                "theme": {"paper": "cream", "accent": "business", "page_size": "5.5in 8.5in"},
                "cover": {"image": ""},
                "parts": [{"slug": "afterword", "kind": "afterword", "label": "နောက်ဆက်တွဲ", "mode": "essay", "files": ["translated/afterword_my.md"]}],
            }), encoding="utf-8")

            res = bind_release(cfg_path, build_pdf=True, build_epub=True, render_qa=False)
            self.assertTrue(Path(res["pdf"]["path"]).is_file())
            from core.pdf_binder import _compose_book_html, load_parts_from_config
            from core.yaml_io import loads_yaml
            cfg_loaded = loads_yaml(cfg_path.read_text(encoding="utf-8"))
            pdf_html = _compose_book_html(load_parts_from_config(cfg_loaded, bdir), cfg_loaded, {}, None)
            self.assertIn("line-height: 1.9", pdf_html)
            self.assertIn('<span class="latin-inline">Marketing Strategy</span>', pdf_html)
            self.assertIn('id="afterword"', pdf_html)
            self.assertIn("ပထမအချက်", pdf_html)
            self.assertIn("Compound Interest", pdf_html)

            epub_path = Path(res["epub"]["output_epub"])
            validate_epub_archive(epub_path)
            with zipfile.ZipFile(epub_path, "r") as zf:
                css = zf.read("OEBPS/styles/book.css").decode("utf-8")
                af_xml = zf.read("OEBPS/afterword.xhtml").decode("utf-8")
                self.assertIn("PyanSoLatin", css)
                self.assertIn("size-adjust: 88%", css)
                self.assertNotIn(".latin-inline", css)  # zero double-shrink
                self.assertIn("Compound Interest", af_xml)


if __name__ == "__main__":
    unittest.main()
