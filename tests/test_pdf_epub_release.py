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


if __name__ == "__main__":
    unittest.main()
