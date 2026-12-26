"""End-to-end tests for original cover extraction, Mode B pass-through/fallback, and Mode A cover handling."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.env import check_environment
from core.epub_splicer import splice_epub, validate_epub_archive
from core.ingest import extract_epub_cover, extract_epub_segments, inspect_book
from core.pdf_binder import bind_release
from core.yaml_io import dumps_yaml


def _make_solid_png(path: Path, rgb: tuple[int, int, int], size: tuple[int, int] = (400, 600)) -> Path:
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, rgb)
    draw = ImageDraw.Draw(im)
    stripe_col = (min(255, rgb[0] + 40), min(255, rgb[1] + 40), min(255, rgb[2] + 40))
    draw.rectangle([0, size[1] - 32, size[0], size[1]], fill=stripe_col)
    im.save(path, format="PNG")
    return path


def _make_solid_jpg(path: Path, rgb: tuple[int, int, int], size: tuple[int, int] = (400, 600)) -> Path:
    from PIL import Image
    Image.new("RGB", size, rgb).save(path, format="JPEG", quality=90)
    return path


def _build_test_epub(epub_path: Path, *, version: str = "3.0", include_cover: bool = True, cover_ext: str = ".jpg") -> Path:
    cover_bytes = b""
    if include_cover:
        tmp_cov = epub_path.parent / f"_tmp_cov{cover_ext}"
        if cover_ext == ".png":
            _make_solid_png(tmp_cov, (24, 42, 68))
        else:
            _make_solid_jpg(tmp_cov, (24, 42, 68))
        cover_bytes = tmp_cov.read_bytes()
        tmp_cov.unlink()

    mtype = "image/png" if cover_ext == ".png" else "image/jpeg"
    cov_item = ""
    cov_meta = ""
    if include_cover:
        if version.startswith("3"):
            cov_item = f'<item id="cov" href="images/cover{cover_ext}" media-type="{mtype}" properties="cover-image"/>'
        else:
            cov_item = f'<item id="cov" href="images/cover{cover_ext}" media-type="{mtype}"/>'
            cov_meta = '<meta name="cover" content="cov"/>'

    nav_item = '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>' if version.startswith("3") else ""
    cover_xhtml_item = '<item id="coverpage" href="cover.xhtml" media-type="application/xhtml+xml"/>' if include_cover else ""
    cover_spine = '<itemref idref="coverpage"/>' if include_cover else ""
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="{version}" unique-identifier="uid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="uid">urn:uuid:1234</dc:identifier>
    <dc:title>Midnight Courtyard</dc:title>
    <dc:creator>Test Author</dc:creator>
    <dc:language>en</dc:language>
    {cov_meta}
  </metadata>
  <manifest>
    {cov_item}
    {cover_xhtml_item}
    {nav_item}
    <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
  </manifest>
  <spine toc="ncx">
    {cover_spine}
    <itemref idref="ch1"/>
  </spine>
</package>"""
    ch1 = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Ch 1</title></head>
<body><h1>Chapter One</h1><p>A quiet night in the courtyard.</p></body></html>"""
    cover_xhtml = f"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Cover</title></head>
<body><img src="images/cover{cover_ext}" alt="Cover"/></body></html>"""
    nav_xhtml = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>TOC</title></head>
<body><nav epub:type="toc"><ol><li><a href="ch1.xhtml">Chapter One</a></li></ol></nav></body></html>"""
    ncx = """<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head><meta name="dtb:uid" content="urn:uuid:1234"/></head>
  <docTitle><text>Midnight Courtyard</text></docTitle>
  <navMap><navPoint id="np1" playOrder="1"><navLabel><text>Chapter One</text></navLabel><content src="ch1.xhtml"/></navPoint></navMap>
</ncx>"""
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""

    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container)
        zf.writestr("OEBPS/content.opf", opf)
        zf.writestr("OEBPS/ch1.xhtml", ch1)
        zf.writestr("OEBPS/toc.ncx", ncx)
        if version.startswith("3"):
            zf.writestr("OEBPS/nav.xhtml", nav_xhtml)
        if include_cover:
            zf.writestr(f"OEBPS/images/cover{cover_ext}", cover_bytes)
            zf.writestr("OEBPS/cover.xhtml", cover_xhtml)
    return epub_path


class TestCoverPipeline(unittest.TestCase):
    def test_epub3_and_epub2_cover_detection_and_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep3 = _build_test_epub(Path(td) / "b3.epub", version="3.0", cover_ext=".jpg")
            info3 = inspect_book(ep3)
            self.assertTrue(info3["has_cover"])
            self.assertEqual(info3["cover_href"], "OEBPS/images/cover.jpg")

            ext3 = extract_epub_cover(ep3, Path(td) / "assets3")
            self.assertTrue(ext3["found"])
            self.assertEqual(ext3["detection_source"], "epub3_property")
            self.assertTrue(Path(ext3["cover_path"]).is_file())
            self.assertEqual(
                set(ext3.keys()),
                {"found", "source_epub", "cover_path", "archive_path", "media_type", "detection_source", "title", "author"},
            )

            ep2 = _build_test_epub(Path(td) / "b2.epub", version="2.0", cover_ext=".png")
            ext2 = extract_epub_cover(ep2, Path(td) / "assets2")
            self.assertTrue(ext2["found"])
            self.assertEqual(ext2["detection_source"], "epub2_meta")
            self.assertEqual(Path(ext2["cover_path"]).suffix, ".png")
            self.assertEqual(
                set(ext2.keys()),
                {"found", "source_epub", "cover_path", "archive_path", "media_type", "detection_source", "title", "author"},
            )

    def test_mode_b_embeds_original_cover_as_is_and_typographic_fallback(self) -> None:
        env = check_environment()
        if not env["ready_for_mode_b"]:
            self.skipTest("WeasyPrint or Myanmar fonts unavailable")

        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "cov-book"
            adir = bdir / "assets"
            tdir = bdir / "translated"
            adir.mkdir(parents=True)
            tdir.mkdir(parents=True)

            orig_cov = _make_solid_jpg(adir / "original_cover.jpg", (238, 105, 33))
            (tdir / "ch1.md").write_text("## အခန်း (၁)\n\nသန်းခေါင်ယံ ဥယျာဉ်ထဲက တိတ်ဆိတ်သော ညတစ်ည။\n", encoding="utf-8")

            # Case 1: Original cover image passed straight through as-is (byte-identical in Clean EPUB 3)
            cfg_orig = bdir / "release_orig.yaml"
            cfg_orig.write_text(dumps_yaml({
                "schema_version": 1,
                "book": {
                    "title_my": "သန်းခေါင်ယံ ဥယျာဉ်",
                    "title_en": "Midnight Courtyard",
                    "author_my": "စာရေးဆရာ",
                    "author_en": "Test Author",
                    "genre": "literary",
                },
                "theme": {"paper": "cream", "accent": "literary", "page_size": "5.5in 8.5in"},
                "cover": {"image": "assets/original_cover.jpg", "show_imprint": True},
                "parts": [{"slug": "ch1", "kind": "front_essay", "mode": "essay", "label": "အခန်း (၁)", "files": ["translated/ch1.md"]}],
            }), encoding="utf-8")
            res_orig = bind_release(cfg_orig, build_pdf=True, build_epub=True)
            self.assertTrue(res_orig["cover_image"].endswith(".jpg"))
            self.assertTrue(orig_cov.is_file())
            with zipfile.ZipFile(res_orig["epub"]["output_epub"], "r") as zf:
                self.assertIn("OEBPS/images/cover.jpg", zf.namelist())
                self.assertEqual(zf.read("OEBPS/images/cover.jpg"), orig_cov.read_bytes())

            # Case 2: No cover image -> minimal typographic fallback cover PNG
            cfg_fallback = bdir / "release_fallback.yaml"
            cfg_fallback.write_text(dumps_yaml({
                "schema_version": 1,
                "book": {"title_my": "အလင်းရောင်", "title_en": "Light"},
                "theme": {"paper": "cream", "accent": "default", "page_size": "5.5in 8.5in"},
                "cover": {"image": "", "show_imprint": False},
                "parts": [{"slug": "ch1", "kind": "front_essay", "mode": "essay", "label": "အခန်း (၁)", "files": ["translated/ch1.md"]}],
            }), encoding="utf-8")
            res_fb = bind_release(cfg_fallback, build_pdf=False, build_epub=True)
            self.assertTrue(res_fb["cover_image"].endswith(".png"))
            self.assertTrue(Path(res_fb["cover_image"]).is_file())

    def test_mode_a_splice_replaces_jpg_with_png_and_injects_cover(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            new_cov = _make_solid_png(td_p / "cover_final.png", (42, 70, 58))

            ep_jpg = _build_test_epub(td_p / "src_jpg.epub", version="3.0", include_cover=True, cover_ext=".jpg")
            sdir1 = td_p / "segs1"
            extract_epub_segments(ep_jpg, sdir1)
            for sf in sdir1.glob("*.source.json"):
                data = json.loads(sf.read_text(encoding="utf-8"))
                for s in data["segments"]:
                    s["burmese"] = "မြန်မာဘာသာ"
                (sdir1 / sf.name.replace(".source.json", ".my.json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            out1 = td_p / "out_jpg_to_png.epub"
            res1 = splice_epub(ep_jpg, sdir1, out1, cover_image=new_cov)
            self.assertTrue(res1["cover_replaced"])
            validate_epub_archive(out1)
            with zipfile.ZipFile(out1, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("OEBPS/images/cover.png", names)
                self.assertNotIn("OEBPS/images/cover.jpg", names)
                self.assertIn("images/cover.png", zf.read("OEBPS/cover.xhtml").decode("utf-8"))
                self.assertIn('media-type="image/png"', zf.read("OEBPS/content.opf").decode("utf-8"))

            ep_nocov = _build_test_epub(td_p / "src_nocov.epub", version="3.0", include_cover=False)
            sdir2 = td_p / "segs2"
            extract_epub_segments(ep_nocov, sdir2)
            for sf in sdir2.glob("*.source.json"):
                data = json.loads(sf.read_text(encoding="utf-8"))
                for s in data["segments"]:
                    s["burmese"] = "မြန်မာစာ"
                (sdir2 / sf.name.replace(".source.json", ".my.json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            out2 = td_p / "out_injected.epub"
            res2 = splice_epub(ep_nocov, sdir2, out2, cover_image=new_cov)
            self.assertTrue(res2["cover_replaced"])
            validate_epub_archive(out2)
            with zipfile.ZipFile(out2, "r") as zf:
                self.assertIn("OEBPS/images/pyanso_cover.png", set(zf.namelist()))
                opf = zf.read("OEBPS/content.opf").decode("utf-8")
                self.assertIn('properties="cover-image"', opf)
                self.assertIn('name="cover"', opf)


if __name__ == "__main__":
    unittest.main()
