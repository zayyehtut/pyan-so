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

    def test_glossary_slice_and_impact(self) -> None:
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
            gp = bdir / "glossary.yaml"
            save_glossary(gp, [
                {"term": "teleology", "burmese": "ရည်ရွယ်ချက်ဝါဒ", "type": "exact"},
                {"term": "flour", "burmese": "ဂျုံမှုန့်", "type": "exact"},
            ])
            snapshot_glossary_state(bdir, gp)
            # Change teleology only
            save_glossary(gp, [
                {"term": "teleology", "burmese": "ဦးတည်ချက်ဝါဒ", "type": "exact"},
                {"term": "flour", "burmese": "ဂျုံမှုန့်", "type": "exact"},
            ])
            imp = glossary_impact(bdir, gp)
            self.assertEqual(len(imp["changed_terms"]), 1)
            self.assertEqual([u["unit_id"] for u in imp["affected_units"]], ["s01"])

            loaded = load_glossary(gp)
            self.assertEqual(len(slice_active_glossary(loaded, "Add flour here")), 1)

    def test_doctor_returns_valid_shape(self) -> None:
        info = check_environment()
        self.assertIn("python_executable", info)
        self.assertIn("fonts", info)
        self.assertTrue(info["ready_for_mode_a"])


if __name__ == "__main__":
    unittest.main()
