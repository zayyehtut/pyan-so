---
name: pyan-so-translate
description: >-
  Use this skill when translating chapters, sessions, or XHTML DOM segments of a
  calibrated book into Burmese. Plans resumable sequential or wave-based parallel
  execution from book_state.json, runs mandatory Two-Pass Editorial Polish, checks
  objective Burmese QA (no numeric score gate), prunes noisy glossary terms, and
  handles glossary-change impact updates.
---

# ပြန်ဆို (Pyan So) — Stage 2–3: Resumable Translation & Two-Pass Polish

Read [`references/burmese-editorial-craft.md`](./references/burmese-editorial-craft.md) before drafting or editing any Burmese prose.

## Prerequisites
- Confirm `"voice_bible_locked": true` in `book_state.json` (run `pyan-so-calibrate` first if unlocked).

## Steps

1. **Plan work & detect manual edits:**
   - Call `pyanso_plan_work` on `books/<slug>/`.
   - Respect `human_edited_detected` and `human_locked` entries — NEVER overwrite them without explicit user approval.
   - Follow Smart Scale-Up:
     - `strategy: "sequential"` (`<= 3` pending units) → translate directly in this session.
     - `strategy: "parallel_waves"` (`> 3` pending units) → launch `invoke_subagent` (`self`, 3–5 units per wave), giving each subagent the locked `voice_bible.md`, session-sliced active glossary, and exact source packet or segment JSON path.
   - If a wave pauses due to quota limits, call `pyanso_plan_work` next turn to resume cleanly from the next pending unit.

2. **Extract inputs:**
   - **Mode B (Prose / Print PDF / Clean EPUB 3):** Call `pyanso_extract_session` (~2,000–3,800 source words per reading session) into `packets/session_NN_{source,packet}.md`.
   - **Mode A (Lossless Original-XHTML EPUB Splice):** Call `pyanso_extract_segments` into `segments/<NNN>_<slug>.source.json`. Never expose raw XHTML to translation — edit ONLY `burmese` strings inside `segments/<NNN>_<slug>.my.json`, preserving every `[[t:N]]...[[/t:N]]` and `[[void:N]]` placeholder verbatim.

3. **Execute Mandatory Two-Pass Translation:**
   - **Pass 1 (Meaning-First Draft):** Translate 100% of ideas, examples, quotes, emphasis, and dialogue turns faithfully into `translated/session_NN_draft.md` (or draft JSON). Zero omissions, zero summaries.
   - **Pass 2 (Read-Aloud Burmese-Ear Polish):** Write `translated/session_NN_my.md` (or final `*.my.json`) stepping back from English syntax: kill calques, unroll long left-branching modifiers, trim copula bloat, protect distinct character voices, and verify parity against source.

4. **Objective Technical QA (Zero Score Gate):**
   - Call `pyanso_check_burmese` (`in_place: true`) with `source_path` and `glossary_path`. (`PostToolUse` hook also auto-checks on write.)
   - Fix every hard fail (`V1.zawgyi`, `V11.zawgyi_zero`, `V8.untranslated_block`, `V12.stray_asterisk`, `V13.placeholder_mismatch`) and any `turn_parity` mismatch.
   - Treat `telemetry` strictly as informational visibility — **never** distort natural Burmese words to lower a count.

5. **Glossary Hygiene & Mid-Book Changes:**
   - Use Addition-by-Subtraction pruning: remove ordinary polysemous words from `glossary.yaml` if forcing them harms natural Burmese flow.
   - Whenever a `glossary.yaml` term changes mid-book, call `pyanso_glossary_impact`, patch **only** the listed non-locked `affected_units` (checking original English source first), then re-snapshot with `snapshot: true`.
