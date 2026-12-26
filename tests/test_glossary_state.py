"""Unit tests for core/yaml_io.py, core/state.py, and core/glossary.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.env import check_environment
from core.glossary import glossary_impact, load_glossary, save_glossary, slice_active_glossary, snapshot_glossary_state
from core.state import init_book_workspace, is_file_human_locked, plan_work, set_human_lock, update_unit_state
from core.yaml_io import dumps_yaml, loads_yaml


class TestYamlStateGlossary(unittest.TestCase):
    def test_stdlib_yaml_roundtrip_unicode(self) -> None:
        sample = {
            "schema_version": 1,
            "book": {
                "title_my": "အမုန်းခံရဲတဲ့ သတ္တိ",
                "author_en": "Ichiro Kishimi & Fumitake Koga",
                "flag": True,
                "empty_list": [],
                "empty_dict": {},
                "note": "Value: with colon # not comment",
            },
            "entries": [
                {
                    "term": "Separation of tasks",
                    "burmese": "တာဝန်ခွဲခြားခြင်း",
                    "type": "exact",
                    "context_hints": ["task", "responsibility"],
                    "notes": "Key concept",
                }
            ],
        }
        dumped = dumps_yaml(sample, force_stdlib=True)
        parsed = loads_yaml(dumped, force_stdlib=True)
        self.assertEqual(parsed, sample)

    def test_workspace_plan_wave_and_human_edit_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "demo-book"
            units = [
                {"id": f"s{i:02d}", "title": f"Session {i}", "source_file": f"packets/s{i:02d}.md", "output_file": f"translated/s{i:02d}_my.md"}
                for i in range(1, 6)
            ]
            init_book_workspace(bdir, title_en="Demo", author_en="A & B", units=units)
            for i in range(1, 6):
                (bdir / "packets" / f"s{i:02d}.md").write_text("teleology Adlerian concept", encoding="utf-8")

            p1 = plan_work(bdir, wave_size=3)
            self.assertEqual(p1["strategy"], "parallel_waves")
            self.assertEqual(len(p1["waves"]), 2)
            self.assertEqual(len(p1["waves"][0]), 3)

            # Finish s01 & s02, lock s01
            out1 = bdir / "translated" / "s01_my.md"
            out1.write_text("မင်္ဂလာပါ။", encoding="utf-8")
            update_unit_state(bdir, "s01", status="polished")
            set_human_lock(bdir, "s01", True)
            locked, reason = is_file_human_locked(out1)
            self.assertTrue(locked)
            self.assertIn("human_locked", reason)

            out2 = bdir / "translated" / "s02_my.md"
            out2.write_text("ဒုတိယ အခန်း။", encoding="utf-8")
            update_unit_state(bdir, "s02", status="drafted")
            # Simulate manual human edit on s02
            out2.write_text("ဒုတိယ အခန်း (လူကိုယ်တိုင် ပြင်ပြီး)။", encoding="utf-8")

            from core.state import lock_voice_bible, load_state
            self.assertFalse(load_state(bdir)["voice_bible_locked"])
            lock_voice_bible(bdir, True)
            self.assertTrue(load_state(bdir)["voice_bible_locked"])

            p2 = plan_work(bdir, wave_size=3)
            self.assertEqual(p2["locked_count"], 1)
            self.assertEqual(len(p2["human_edited_detected"]), 1)
            self.assertEqual(p2["human_edited_detected"][0]["unit_id"], "s02")
            self.assertEqual(p2["strategy"], "sequential")  # s03, s04, s05 = 3 pending
            s02_entry = next(u for u in load_state(bdir)["units"] if u["id"] == "s02")
            self.assertTrue(s02_entry["source_sha256"])

    def test_glossary_json_and_legacy_yaml_impact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "gbook"
            init_book_workspace(
                bdir,
                title_en="G",
                units=[
                    {"id": "s01", "source_file": "packets/s01.md", "output_file": "translated/s01_my.md", "status": "polished"},
                    {"id": "s02", "source_file": "packets/s02.md", "output_file": "translated/s02_my.md", "status": "polished"},
                ],
            )
            (bdir / "packets" / "s01.md").write_text("This covers teleology carefully.", encoding="utf-8")
            (bdir / "packets" / "s02.md").write_text("Unrelated chapter about cooking.", encoding="utf-8")
            gp = bdir / "glossary.json"
            self.assertTrue(gp.is_file())
            self.assertFalse((bdir / "glossary.yaml").exists())
            save_glossary(gp, [
                {"term": "teleology", "burmese": "ရည်ရွယ်ချက်: “ဝါဒ”", "type": "exact", "note": "colon & quotes safe"},
                {"term": "flour", "burmese": "ဂျုံမှုန့်", "type": "exact"},
            ])
            snapshot_glossary_state(bdir)
            # Change teleology only
            save_glossary(gp, [
                {"term": "teleology", "burmese": "ဦးတည်ချက်ဝါဒ", "type": "exact"},
                {"term": "flour", "burmese": "ဂျုံမှုန့်", "type": "exact"},
            ])
            imp = glossary_impact(bdir)
            self.assertEqual(len(imp["changed_terms"]), 1)
            self.assertEqual([u["unit_id"] for u in imp["affected_units"]], ["s01"])

            loaded = load_glossary(gp)
            self.assertEqual(len(slice_active_glossary(loaded, "Add flour here")), 1)

            # Backwards compatibility: legacy glossary.yaml still resolves when glossary.json absent
            legacy_dir = Path(td) / "legacy-book"
            legacy_dir.mkdir()
            legacy_yaml = legacy_dir / "glossary.yaml"
            save_glossary(legacy_yaml, [{"term": "karma", "burmese": "ကံ", "type": "exact"}])
            from core.glossary import resolve_glossary_path
            self.assertEqual(resolve_glossary_path(legacy_dir), legacy_yaml)
            self.assertEqual(load_glossary(legacy_yaml)[0]["burmese"], "ကံ")

    def test_bundle_unbundle_zip_slip_and_home_env(self) -> None:
        import os
        import zipfile
        from core.state import bundle_workspace, default_books_root, unbundle_workspace

        orig_home = os.environ.get("PYAN_SO_HOME")
        try:
            os.environ["PYAN_SO_HOME"] = "/tmp/custom-pyanso-home"
            self.assertEqual(default_books_root(), Path("/tmp/custom-pyanso-home"))
        finally:
            if orig_home is None:
                os.environ.pop("PYAN_SO_HOME", None)
            else:
                os.environ["PYAN_SO_HOME"] = orig_home

        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "pack-book"
            init_book_workspace(bdir, title_en="Pack Test")
            (bdir / "translated" / "s01_my.md").write_text("မင်္ဂလာပါ။\n", encoding="utf-8")
            (bdir / "release" / "_pyanso_book.html").write_text("<html>transient</html>", encoding="utf-8")
            qa_dir = bdir / "release" / "qa_pages"
            qa_dir.mkdir(parents=True)
            (qa_dir / "page_001.png").write_bytes(b"png")

            bun = bundle_workspace(bdir)
            zpath = Path(bun["bundle_path"])
            self.assertTrue(zpath.is_file())
            with zipfile.ZipFile(zpath, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("pack-book/book_state.json", names)
                self.assertIn("pack-book/glossary.json", names)
                self.assertNotIn("pack-book/release/_pyanso_book.html", names)
                self.assertNotIn("pack-book/release/qa_pages/page_001.png", names)

            dest = Path(td) / "out-root"
            unb = unbundle_workspace(zpath, dest_dir=dest)
            self.assertTrue(unb["has_state"])
            self.assertTrue((Path(unb["book_dir"]) / "translated" / "s01_my.md").is_file())

            evil_zip = Path(td) / "evil.zip"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../escape.txt", "pwned")
            with self.assertRaises(ValueError):
                unbundle_workspace(evil_zip, dest_dir=dest)

    def test_doctor_returns_valid_shape(self) -> None:
        info = check_environment()
        self.assertIn("python_executable", info)
        self.assertIn("fonts", info)
        self.assertTrue(info["ready_for_mode_a"])


if __name__ == "__main__":
    unittest.main()
