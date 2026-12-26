"""Unit tests for core/qa.py (fixed ZAWGYI_ZERO_RE, anti-Goodhart, parity, typed glossary)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.qa import (
    ZAWGYI_ZERO_RE,
    check_burmese_text,
    check_file,
    check_segment_json,
    normalize_burmese_line,
    validate_placeholders,
)


class TestQA(unittest.TestCase):
    def test_zawgyi_zero_fixed_allows_legitimate_doubled_wa(self) -> None:
        self.assertIsNone(ZAWGYI_ZERO_RE.search("ဝဝ"))
        self.assertIsNone(ZAWGYI_ZERO_RE.search("ဝဝကြီး လှနေတယ်"))
        self.assertIsNone(ZAWGYI_ZERO_RE.search("၂၀၂၆"))  # real digits

        self.assertIsNotNone(ZAWGYI_ZERO_RE.search("၂ဝ၂၆"))  # digit + letter wa
        self.assertIsNotNone(ZAWGYI_ZERO_RE.search("၁ဝ"))    # digit + letter wa
        self.assertIsNotNone(ZAWGYI_ZERO_RE.search("ဝ၅"))    # letter wa + digit

    def test_safe_autofixes_and_no_score_gate(self) -> None:
        dirty = "ရှင် ရွှင်လန်း ပါတယ် . သူပြောတာ နော့ ။။ Adlerianစိတ်ပညာ `systemကို` https://example.com/a.b"
        # Build explicit bad ရှ with asat
        dirty = dirty.replace("ရှင်", "\u101b\u103a\u103eင်")
        fixed, fixes = normalize_burmese_line(dirty)
        self.assertIn("\u101b\u103eင်", fixed)
        self.assertIn("လန်းပါတယ်", fixed)
        self.assertIn("နော်။", fixed)
        self.assertNotIn("။။", fixed)
        self.assertIn("Adlerian စိတ်ပညာ", fixed)
        # Code span and URL untouched
        self.assertIn("`systemကို`", fixed)
        self.assertIn("https://example.com/a.b", fixed)
        self.assertTrue(len(fixes) >= 4)

    def test_natural_burmese_hmu_never_fails_and_no_fluency_score(self) -> None:
        prose = (
            "ဆက်ဆံရေးရဲ့ သက်ရောက်မှုနဲ့ ယုံကြည်မှုဟာ လူ့ဘဝမှာ အရေးကြီးတဲ့ ခံစားချက်တွေ ဖြစ်ပါတယ်။ "
            "ဝဝကြီး ပြုံးရယ်ရင်း စကားပြောကြတယ်။"
        )
        _, report = check_burmese_text(prose, auto_fix=False)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["hard_fails"], [])
        self.assertNotIn("fluency_score", report)
        self.assertGreaterEqual(report["telemetry"]["hmu_count"], 2)

    def test_hard_fails_caught(self) -> None:
        bad = "၂ဝ၂၆ ခုနှစ်\n\u1060 zawgyi\n*unclosed bold\n"
        _, report = check_burmese_text(bad, auto_fix=False)
        rules = {hf["rule"] for hf in report["hard_fails"]}
        self.assertIn("V11.zawgyi_zero", rules)
        self.assertIn("V1.zawgyi", rules)
        self.assertIn("V12.stray_asterisk", rules)
        self.assertEqual(report["status"], "fail")

    def test_untranslated_block_caught(self) -> None:
        en_block = " ".join(["word"] * 28) + "."
        _, report = check_burmese_text(en_block, auto_fix=False)
        self.assertIn("V8.untranslated_block", {hf["rule"] for hf in report["hard_fails"]})

    def test_speaker_turn_parity(self) -> None:
        src = "YOUTH: Wait.\nPHILOSOPHER: Yes?\nYOUTH: Really?\n"
        good_my = "**လူငယ်** — နေပါဦး။\n**ဒဿနပညာရှင်** — ဟုတ်လား။\n**လူငယ်** — တကယ်လား။\n"
        bad_my = "**လူငယ်** — နေပါဦး။\n**ဒဿနပညာရှင်** — ဟုတ်လား။\n"
        _, ok = check_burmese_text(good_my, source_text=src)
        _, fail = check_burmese_text(bad_my, source_text=src)
        self.assertEqual(ok["status"], "pass")
        self.assertTrue(ok["turn_parity"]["match"])
        self.assertEqual(fail["status"], "fail")
        self.assertFalse(fail["turn_parity"]["match"])

    def test_placeholder_validation_and_segment_json(self) -> None:
        src_ph = "Hello [[t:0]]world[[/t:0]][[void:1]]!"
        self.assertEqual(validate_placeholders(src_ph, "မင်္ဂလာပါ [[t:0]]ကမ္ဘာ[[/t:0]][[void:1]]။"), [])
        self.assertTrue(validate_placeholders(src_ph, "မင်္ဂလာပါ [[t:0]]ကမ္ဘာ။"))
        self.assertTrue(validate_placeholders(src_ph, "မင်္ဂလာပါ [[/t:0]][[t:0]]ကမ္ဘာ[[void:1]]။"))

        with tempfile.TemporaryDirectory() as td:
            src_p = Path(td) / "s.source.json"
            tgt_p = Path(td) / "s.my.json"
            src_p.write_text(json.dumps({"segments": [{"id": "s1", "text": src_ph}]}), encoding="utf-8")
            tgt_p.write_text(json.dumps({"segments": [{"id": "s1", "burmese": "မင်္ဂလာပါ [[t:0]]ကမ္ဘာ[[/t:0]][[void:1]] ။"}]}), encoding="utf-8")
            rep = check_segment_json(tgt_p, src_p, in_place=True)
            self.assertEqual(rep["status"], "pass")
            updated = json.loads(tgt_p.read_text(encoding="utf-8"))
            self.assertNotIn(" ။", updated["segments"][0]["burmese"])

    def test_typed_glossary_domain_hints(self) -> None:
        entries = [
            {"term": "teleology", "burmese": "ရည်ရွယ်ချက်ဝါဒ", "type": "exact"},
            {"term": "trust", "burmese": "ယုံကြည်မှု", "type": "domain_context", "context_hints": ["adler", "relationship"]},
        ]
        src_no_hint = "We discuss teleology and ordinary trust today."
        _, rep = check_burmese_text("ဒီနေ့ ရည်ရွယ်ချက်ဝါဒကို ဆွေးနွေးကြမယ်။", source_text=src_no_hint, glossary_entries=entries)
        self.assertEqual(rep["glossary_warnings"], [])
        src_with_hint = "In Adlerian relationship theory, trust matters."
        _, rep2 = check_burmese_text("ဒီနေ့ ဆွေးနွေးကြမယ်။", source_text=src_with_hint, glossary_entries=entries)
        self.assertEqual(len(rep2["glossary_warnings"]), 1)
        self.assertEqual(rep2["glossary_warnings"][0]["term"], "trust")

    def test_v14_anti_summary_guard(self) -> None:
        para = "This is a detailed English paragraph explaining human courage and practical choices across difficult seasons of life. "
        src_long = "\n\n".join([para * 1 for _ in range(8)])
        # Short summary fails both char_ratio and paragraph_ratio
        _, rep_bad = check_burmese_text("ဒီအခန်းက သတ္တိအကြောင်း အကျဉ်းချုပ်ပါ။", source_text=src_long)
        bad_rules = {hf["rule"] for hf in rep_bad["hard_fails"]}
        self.assertIn("V14.possible_summary", bad_rules)
        self.assertIn("V14.paragraph_drop", bad_rules)

        # Splitting paragraphs (my_paras > src_paras) with rich Burmese prose passes cleanly
        my_para = "လူ့ဘဝမှာ ခက်ခဲတဲ့ အချိန်ကာလတွေကို ရင်ဆိုင်ရတဲ့အခါ သတ္တိနဲ့ လက်တွေ့ကျတဲ့ ရွေးချယ်မှုတွေဟာ အရေးအကြီးဆုံး ဖြစ်ပါတယ်။"
        my_split = "\n\n".join([my_para for _ in range(10)])
        _, rep_ok = check_burmese_text(my_split, source_text=src_long)
        self.assertEqual(rep_ok["status"], "pass")
        self.assertEqual(rep_ok["anti_summary"]["status"], "ok")

        # Short snippets (< 400 non-ws chars) skip anti-summary check
        _, rep_short = check_burmese_text("မင်္ဂလာပါ။", source_text="Hello there, friend.")
        self.assertIsNone(rep_short["anti_summary"])
        self.assertEqual(rep_short["status"], "pass")


if __name__ == "__main__":
    unittest.main()
