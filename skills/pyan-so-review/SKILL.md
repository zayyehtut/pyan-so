---
name: pyan-so-review
description: >-
  Use this skill for targeted Adversarial Editorial QA on full-book releases (avoiding
  redundant 3x token burn on clean chapters) or on-demand chapter audits. Catches
  subtle defects regex cannot see: polarity/negation flips, cross-chapter callback
  and transliteration drift, orphan speaker continuations, omissions, and voice bleed.
---

# ပြန်ဆို (Pyan So) — Stage 3B: Targeted Adversarial Editorial Review

Mechanical linters (`pyanso_check_burmese`) verify script integrity, turn parity, and `V14` anti-summary ratios, but **cannot** catch subtle meaning errors.

## Targeted Review Mode (Default for Full Books)

To protect output tokens without dropping literary quality, avoid running a full 3rd pass blindly across every clean chapter:
1. Prioritize:
   - Any unit flagged by `pyanso_check_burmese` (`glossary_warnings`, `anti_summary.status == "warn"`, or unusually high telemetry outliers)
   - **Chapter 1** (sets reader trust & voice anchor) and the **Final Chapter / Afterword**
   - A lightweight **cross-chapter callback & transliteration consistency sweep** across all `translated/*_my.md` files (proper nouns, `phrase_callback` entries, numeral script consistency)
2. Run an exhaustive every-chapter audit only when explicitly requested by the user.

## The 4 High-Impact Failure Modes to Hunt

1. **Polarity / Negation Inversions**
   - Rhetorical questions and double negatives frequently flip in fast translation (*"Why don't you think so?"*, `unless`, `hardly`, `not only... but also`, ironic retorts). Verify directly against the English source.
2. **Cross-Chapter Callback & Proper-Noun Drift**
   - Confirm late chapters recall earlier `phrase_callback` quotes verbatim and spell recurring proper nouns identically to `glossary.json`.
3. **Omissions & Speaker Attribution**
   - Check unlabelled continuation paragraphs after speaker turns, short emotional interjections (`Ha-ha.`, `Wait.`, `I am?`), parenthetical asides, and dual-author afterwords so no line drops or drifts onto the wrong speaker.
4. **Voice Bleed, Register Slip & Over-Glossing**
   - Verify speaker pronouns and Narrative vs. Dialogue register match `voice_bible.md` (no stiff `သည်/၏` inside spoken quotes; no chatty fillers in editorial prose), confirm single numeral script (`၀–၉` vs `0–9`), and trim unnecessary parenthetical English on ordinary words.

## Source-Verified Micro-Edit Protocol

1. Read the English source segment alongside the polished Burmese file.
2. Record concrete defects with exact line/segment IDs, original English snippet, current Burmese, and proposed micro-edit.
3. **Skip `human_locked` units** unless the user explicitly approves editing them.
4. Apply **minimal surgical edits** directly verified against the source — never rewrite clean passages gratuitously.
5. Re-run `pyanso_check_burmese` (`in_place: true`) on every edited file (CLI: `pyan-so check-burmese <file> --source <src> --glossary pyan-so/<slug>/glossary.json --in-place --json`) and confirm `status: "pass"`. Update status via `pyanso_state` (`action: "update_unit"`, `status: "reviewed"`).
