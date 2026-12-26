---
name: pyan-so-calibrate
description: >-
  Use this skill when starting a new English-to-Burmese book translation (EPUB 2/3,
  Markdown, or TXT). Inspects book DNA, recommends Mode A (Lossless EPUB Splice)
  or Mode B (Print-Grade PDF + Clean EPUB 3), consults the Myanmar Literary Voices
  library, and runs the mandatory 1-step Calibration Gate with 2 contrasting ~200-word
  Gold Calibration Samples before locking voice_bible.md.
---

# ပြန်ဆို (Pyan So) — Stage 1: Book DNA & Voice Calibration

Never start bulk-translating Chapter 1 until the book's Burmese literary voice is calibrated and locked in `voice_bible.md`.

Read [`references/myanmar-literary-voices.md`](./references/myanmar-literary-voices.md) before proposing samples.

## Steps

1. **Check environment & inspect the book:**
   - Call `pyanso_doctor` (CLI fallback: `pyan-so doctor --json` or `python3 cli.py doctor --json`).
   - Call `pyanso_inspect` (CLI: `pyan-so inspect <source> --json`) on the source file (EPUB 2/3, MD, or TXT).
   - Report word count, chapter/session layout, dialogue-turn count, complexity metrics (`images`, `tables`, `footnotes`, `has_cover`), and the recommended publishing mode (`mode_a`, `mode_b`, or `both`).

2. **Initialize the transparent book workspace:**
   - Call `pyanso_init_book` (CLI: `pyan-so init-book books/<slug> --title "..." --author "..." --source <source> --mode <mode> --json`), creating `books/<slug>/` with `book_state.json`, `voice_bible.md`, `glossary.yaml`, and `release_config.yaml`.

3. **Sample the book's voice layers:**
   - Read 3–4 short passages spanning the book's distinct layers (opener/framing, core exposition, peak tension/dialogue, afterword).
   - Draft the **Speaker & Pronoun Matrix** (separate register, self-pronoun, address pronoun, and emotional temperature for every recurring layer/speaker).
   - Seed `glossary.yaml` with **only** proper names, domain concepts, and recurring phrase callbacks using typed rules:
     - `exact` — must stay consistent verbatim (names, coined concepts)
     - `domain_context` — enforced only when `context_hints` appear (protects ordinary polysemy like `trust`, `praise`, `objective`)
     - `character_voice` — speaker-specific verbal tics/idioms
     - `phrase_callback` — recurring mottos/quotes referenced across chapters

4. **Mandatory 1-Step Calibration Gate:**
   - Present **2 contrasting ~200-word Gold Calibration Samples** translated from Chapter 1 using two fitting archetypes from `myanmar-literary-voices.md` (e.g., warmer conversational literary tone vs. crisper modern essay tone).
   - Include the proposed Speaker/Pronoun Matrix and seed `glossary.yaml` count.
   - **STOP and ask the user** which sample (or blend) to lock.

5. **Lock `voice_bible.md` & snapshot glossary:**
   - Write the approved touchstone, pronoun matrix, terminology policy, and chosen Gold Samples into `books/<slug>/voice_bible.md`.
   - Call `pyanso_lock_voice_bible` with `locked: true` (CLI: `pyan-so lock-voice-bible books/<slug> --json`). Never hand-edit `book_state.json`.
   - Call `pyanso_glossary_impact` with `snapshot: true` (CLI: `pyan-so glossary-impact books/<slug> --snapshot --json`) to record initial term hashes.
