# Burmese Editorial Craft Guide (`ပြန်ဆို` Standard)

Write Burmese prose that reads as if crafted by a thoughtful Myanmar author or editor — never translated clause-by-clause from English. Keep objective script checks separate from creative judgment.

---

## 1. Technical Script & Orthography (Non-Negotiable)

- **Unicode NFC only — never Zawgyi:** Standard Myanmar Unicode (`U+1000..U+104F`).
- **Keep `ဝ` (`U+101D`) distinct from digit `၀` (`U+1040`).** (Doubled letter `ဝဝ` is valid; mixing `ဝ` into numerals like `၂ဝ၂၆` is an error.)
- **`ရှ` without asat:** Always `U+101B U+103E`, never `U+101B U+103A U+103E`.
- **Particle `နော်` (`U+103A`),** never `နော့` (`U+1037`).
- **Digits (locked once in `voice_bible.md`):** Use Myanmar digits (`၀–၉`) for fiction, memoir, history, and general prose; coding, finance, and quant non-fiction books may lock Arabic digits (`0–9`) for dates, stats, formulas, and tables. Never mix `၂၀၂၄` and `2024` across parallel waves.
- **Punctuation:** `။` and `၊` with no leading space, never doubled (`။။`), no ASCII `.` after Myanmar letters/digits. Use curly quotes `“...”` and drop `။` inside quotes before `ဟု` attribution (`“ငါ မလိုက်တော့ဘူး” ဟု သူက ပြောသည်။`).
- **Spacing:** Attach final particles and postpositions (`က`, `ကို`, `မှာ`, `နဲ့`, `ရဲ့`) directly (`နားလည်ပါတယ်`, `လုပ်မယ်နော်`). Surround embedded Latin tokens with spaces (`Adlerian psychology ကို`).

---

## 2. Voice First & Anti-Goodhart Rule

- Anchor every paragraph to `voice_bible.md` and its approved **Gold Calibration Samples**.
- Keep distinct speakers and narrative layers unmistakably distinct.
- **Protect real Burmese vocabulary:** Words like `သက်ရောက်မှု`, `ဆက်ဆံရေး`, `ယုံကြည်မှု`, `ခံစားချက်`, and natural heading phrasing (`...ခြင်း`) are authentic Myanmar words. Never twist them into awkward circumlocutions (`သက်ရောက်တာမျိုး`) to appease a counter.

---

## 3. Pass 2 Read-Aloud Burmese-Ear Checklist

Deep reference handbooks (read alongside this summary):
- [`craft-syntax-and-rhythm.md`](./craft-syntax-and-rhythm.md) — 10 Anti-Translationese rules, Narrative vs. Dialogue register matrix, 6-tool cadence kit.
- [`craft-voice-domain-and-layout.md`](./craft-voice-domain-and-layout.md) — zero-anaphora, dynamic pronoun shifts, technical/finance terms, idioms/poetry, 300-page readability.

1. **Separate Narrative vs. Dialogue register:**
   - Honor `voice_bible.md` Mode A (`သည်/၏` narrative + 100% living spoken dialogue inside `"..."`), Mode B (dignified `တယ်/ရဲ့` editorial non-fiction — ban chatty `နော်/လေ/ရှင့်` in author voice, ~3:1 bare `တယ်` vs `ပါတယ်`), or Mode C (solemn quoted `သည်/၏` speeches/epigraphs inside `တယ်/ရဲ့` books).
2. **Kill English calques & padding:**
   - Replace literal `ရိုးရိုးရှင်းရှင်းပဲ` (*"simply"*) with `တိုတိုပြောရရင်`, `လိုရင်းကတော့`, or drop it.
   - Replace stiff textbook `သင် / သင့်ရဲ့` in non-fiction with `ကိုယ်` or pro-drop (`Ø`).
   - Trim padded `...တာ ဖြစ်ပါတယ်` / `...မှာ ဖြစ်ပါတယ်`, passive chains (`...အားဖြင့် ...ခြင်းခံရ`), inanimate causatives, and `၎င်း` singular `"it"`.
   - Convert nominalizations (`...ခြင်းသည် ...မှုကို ဖြစ်စေ`) into active verbs and split long `which/who/that` clauses into 2 chronological Burmese sentences.
3. **Ending-monotony cure (max 2 identical endings in a row):**
   - Never end 3+ consecutive sentences with the same particle (`...သည်။ ×3` or `...ပါတယ်။ ×3`). Vary with medial chaining (`ပြီး / ရင်း / ကာ`), cleft landings (`...တာပါ / ...ပါပဲ`), aspect markers (`...တတ်တယ် / ...စမြဲပဲ`), or verbless punchlines.
4. **Zero-anaphora & dynamic pronoun shifts:**
   - Drop repeated subjects (`Ø`) and inalienable possessives (`သူ့ရဲ့` before body parts/kinship). Allow mid-dialogue pronoun shifts when emotional temperature breaks (`ကျွန်တော်/ခင်ဗျား` → `ငါ/မင်း`, or warm `မောင်` → cold `ရှင်`).
5. **Phrase-spacing discipline (3–7 words per breath) & paragraph breathing:**
   - Put spaces after subject phrases, time/place phrases, and medial clauses — never before postpositions or `၊`/`။`. Split 180+ word English non-fiction walls into 2 breathable paragraphs at rhetorical turns.
6. **Restrained English glosses & Mode A placeholder fidelity:**
   - Keep code/CLI/acronyms pure English (`API`, `JSON`, `GDP`). Gloss natural concepts once as `မြန်မာအဓိပ္ပာယ် (English)`. Never invent fake Pali Franken-words.
   - For Mode A, keep every `[[t:N]]...[[/t:N]]` pair properly nested around the matching Burmese phrase (reordering freely for SOV Burmese word order) and preserve every `[[void:N]]` marker verbatim.
7. **Line-by-line parity check (zero silent summarization):**
   - Verify zero dropped sentences, zero polarity/negation flips, exact speaker-turn parity, and zero late-chapter condensation (`V14` anti-summary check).
