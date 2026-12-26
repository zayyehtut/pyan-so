---
name: pyan-so-translate
description: >-
  Use this skill when translating chapters, sessions, or XHTML DOM segments of a
  calibrated book into Burmese. Plans resumable sequential or wave-based parallel
  execution from book_state.json, runs mandatory Two-Pass Editorial Polish with
  anti-translationese craft handbooks, checks objective Burmese QA + V14 anti-summary
  guard (no numeric score gate), prunes noisy glossary.json terms, and tracks
  glossary-change impact.
---

# ပြန်ဆို (Pyan So) — Stage 2–3: Resumable Translation & Two-Pass Polish

Read these references before drafting or polishing Burmese prose:
- [`references/burmese-editorial-craft.md`](./references/burmese-editorial-craft.md)
- [`references/craft-syntax-and-rhythm.md`](./references/craft-syntax-and-rhythm.md) — 10 Anti-Translationese rules, Narrative vs. Dialogue register matrix, ending-monotony cure
- [`references/craft-voice-domain-and-layout.md`](./references/craft-voice-domain-and-layout.md) — zero-anaphora, dynamic pronoun shifts, domain terms, idioms/poetry, 300-page readability

## Prerequisites
- Confirm `"voice_bible_locked": true` in `book_state.json` (run `pyan-so-calibrate` first if unlocked).

## Steps

1. **Plan work & detect manual edits:**
   - Call `pyanso_state` with `action: "plan"` on `pyan-so/<slug>/` (CLI: `pyan-so plan-work pyan-so/<slug> --json`).
   - Respect `human_edited_detected` and `human_locked` entries — NEVER overwrite them without explicit user approval.
   - Follow Smart Scale-Up:
     - `strategy: "sequential"` (`<= 3` pending units) → translate directly in this session.
     - `strategy: "parallel_waves"` (`> 3` pending units) → launch `invoke_subagent` (`self`, 3–5 units per wave), giving each subagent the locked `voice_bible.md`, session-sliced active glossary, and exact source packet or segment JSON path.
   - If a wave pauses due to quota limits, call `pyanso_state` (`action: "plan"`) next turn to resume cleanly from the next pending unit.

2. **Extract inputs:**
   - **Mode B (Prose / Print PDF / Clean EPUB 3):** Call `pyanso_extract` with `action: "session"` (~2,000–3,800 source words per reading session) into `packets/session_NN_{source,packet}.md` (CLI: `pyan-so extract-session <source> --chapters ... --source-out packets/session_NN_source.md --out packets/session_NN_packet.md --json`). When `source_out` is inside `packets/`, EPUB content `<img>` diagrams are auto-extracted to `assets/figures/` and emitted as `![alt](assets/figures/...)` Markdown blocks.
   - **Mode A (Lossless Original-XHTML EPUB Splice):** Call `pyanso_extract` with `action: "segments"` (CLI: `pyan-so extract-segments <source> segments/ --json`) into `segments/<NNN>_<slug>.source.json`. Edit ONLY `burmese` strings inside `segments/<NNN>_<slug>.my.json`, preserving every `[[t:N]]...[[/t:N]]` pair (reordering naturally for SOV word order) and `[[void:N]]` marker verbatim.

3. **Execute Mandatory Two-Pass Translation:**
   - **Pass 1 (Meaning-First Draft):** Translate 100% of ideas, examples, quotes, emphasis, and dialogue turns faithfully into `translated/session_NN_draft.md` (or draft JSON). Zero omissions, zero summaries.
   - **Pass 2 (Read-Aloud Burmese-Ear Polish):** Write `translated/session_NN_my.md` (or final `*.my.json`) applying the Anti-Translationese rules:
     - Honor Narrative vs. Dialogue register split and single numeral policy locked in `voice_bible.md`.
     - Strip pronoun bloat (zero-anaphora `Ø`, inalienable possessives), allow mid-dialogue pronoun shifts on emotional turns, eliminate `...ခြင်းသည် ...မှုကို` nominalizations and passive chains, and break long `which/who/that` clauses into 2 chronological sentences.
     - Cure ending monotony (never 3+ identical consecutive verb endings) and apply 3–7 word phrase-spacing discipline (split 180+ word English walls into 2 breathable paragraphs).
     - Verify exact meaning parity against the English source inside this pass (zero dropped sentences, zero polarity/negation flips).

4. **Objective Technical QA (Zero Score Gate) & Atomic Checkpoint:**
   - Call `pyanso_check_burmese` (`in_place: true`) with `source_path` and `glossary_path` (CLI: `pyan-so check-burmese <target> --source <src> --glossary pyan-so/<slug>/glossary.json --in-place --json`). (`PostToolUse` hook also auto-checks on write.)
   - Fix every hard fail (`V1.zawgyi`, `V11.zawgyi_zero`, `V8.untranslated_block`, `V12.stray_asterisk`, `V13.placeholder_mismatch`, `V14.possible_summary`, `V14.paragraph_drop`) and any `turn_parity` mismatch.
   - Treat `telemetry` strictly as informational visibility — **never** distort natural Burmese words to lower a count.
   - Checkpoint progress via `pyanso_state` (`action: "update_unit"`, `status: "polished"`; CLI: `pyan-so update-unit pyan-so/<slug> <unit_id> --status polished --source-file ... --output-file ... --json`) so SHA-256 hashes stay valid. Lock human-approved units via `pyanso_state` (`action: "lock_unit"`).

5. **Glossary Hygiene & Mid-Book Changes:**
   - Use Addition-by-Subtraction pruning: remove ordinary polysemous words from `glossary.json` if forcing them harms natural Burmese flow.
   - Whenever a `glossary.json` term changes mid-book, call `pyanso_state` with `action: "glossary_impact"` (CLI: `pyan-so glossary-impact pyan-so/<slug> --json`), patch **only** the listed non-locked `affected_units` (checking original English source first), then re-snapshot with `snapshot: true`.
