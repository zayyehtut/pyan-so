---
name: pyan-so-calibrate
description: >-
  Use this skill when starting a new English-to-Burmese book translation (EPUB 2/3,
  Markdown, or TXT). Inspects book DNA and recurring proper nouns (zero LLM tokens),
  recommends Mode A (Lossless EPUB Splice) or Mode B (Print-Grade PDF + Clean EPUB 3),
  consults the Myanmar Literary Voices library, and runs the mandatory 1-step
  Calibration Gate (Narrative vs. Dialogue register + Numeral lock + 2 contrasting
  ~200-word Gold Calibration Samples) before locking voice_bible.md.
---

# ပြန်ဆို (Pyan So) — Stage 1: Book DNA & Voice Calibration

Never start bulk-translating Chapter 1 until the book's Burmese literary voice is calibrated and locked in `voice_bible.md`.

Read [`references/myanmar-literary-voices.md`](./references/myanmar-literary-voices.md) before proposing samples.

## Steps

1. **Check environment & inspect the book (zero-token proper-noun sweep):**
   - Call `pyanso_doctor` (CLI: `pyan-so doctor --json` or `python3 cli.py doctor --json`).
   - Call `pyanso_inspect` (CLI: `pyan-so inspect <source> --json`) on the source file (EPUB 2/3, MD, or TXT).
   - Report word count, chapter/session layout, dialogue-turn count, complexity metrics (`images`, `tables`, `footnotes`, `has_cover`), the `recurring_proper_nouns` sweep list, and the recommended publishing mode (`mode_a`, `mode_b`, or `both`).

2. **Initialize the unified local book workspace:**
   - Default workspace root is `pyan-so/<slug>` (or `$PYAN_SO_HOME/<slug>` if set).
   - Call `pyanso_state` with `action: "init"` (CLI: `pyan-so init-book pyan-so/<slug> --title "..." --author "..." --source <source> --mode <mode> --json`), creating `book_state.json`, `voice_bible.md`, `glossary.json`, and `release_config.yaml`.

3. **Sample voice layers & lock proper-noun transliterations upfront:**
   - Read 3–4 short passages spanning the book's distinct layers (opener/framing, core exposition, peak tension/dialogue, afterword).
   - Draft the **Speaker & Pronoun Matrix** (separate register, self-pronoun, address pronoun, and emotional temperature for every recurring layer/speaker).
   - Seed `glossary.json` directly from `pyanso_inspect`'s **`recurring_proper_nouns`** list BEFORE parallel waves begin (prevents phonetic transliteration drift such as `ကာနယ်မန်` vs `ခါနီမန်`), keeping only proper names, domain concepts, and recurring callbacks:
     - `exact` — must stay consistent verbatim (names, coined concepts)
     - `domain_context` — enforced only when `context_hints` appear (protects ordinary polysemy)
     - `character_voice` — speaker-specific verbal tics/idioms
     - `phrase_callback` — recurring mottos/quotes referenced across chapters

4. **Mandatory 1-Step Calibration Gate:**
   - Present **2 contrasting ~200-word Gold Calibration Samples** translated from Chapter 1 using two fitting archetypes from `myanmar-literary-voices.md`.
   - **Require dialogue or a blockquote inside both samples** so the user can hear the **Narrative vs. Dialogue register split** (Mode A `သည်/၏` narrative + spoken dialogue, Mode B dignified `တယ်/ရဲ့` editorial, or Mode C hybrid quoted `သည်/၏`).
   - Propose the **Numeral Script Policy** (`၀–၉` Myanmar digits for fiction/memoir/history vs `0–9` Arabic digits for coding/finance/quant — never mix mid-book).
   - Include the proposed Speaker/Pronoun Matrix and seed `glossary.json` count.
   - **STOP and ask the user** which sample (or blend) and numeral policy to lock.

5. **Lock `voice_bible.md` & snapshot `glossary.json`:**
   - Write the approved touchstone, register split, numeral lock, pronoun matrix, terminology policy, and chosen Gold Samples into `pyan-so/<slug>/voice_bible.md`.
   - Call `pyanso_state` with `action: "lock_voice_bible"`, `locked: true` (CLI: `pyan-so lock-voice-bible pyan-so/<slug> --json`). Never hand-edit `book_state.json`.
   - Call `pyanso_state` with `action: "glossary_impact"`, `snapshot: true` (CLI: `pyan-so glossary-impact pyan-so/<slug> --snapshot --json`) to record initial term hashes.
