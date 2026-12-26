---
name: pyan-so-review
description: >-
  Use this skill for independent Adversarial Editorial QA on full-book releases
  or on-demand chapter audits. Catches subtle defects that regex cannot see:
  polarity/negation flips, cross-chapter callback drift, orphan speaker
  continuations, omissions, and voice bleed. Applies source-verified micro-edits only.
---

# ပြန်ဆို (Pyan So) — Stage 3B: Adversarial Editorial Review

Mechanical linters (`pyanso_check_burmese`) verify script integrity and counts, but **cannot** catch meaning errors. Run this independent critic pass before final full-book release (or when requested on a chapter).

## The 4 High-Impact Failure Modes to Hunt

1. **Polarity / Negation Inversions**
   - Rhetorical questions and double negatives frequently flip in fast translation (e.g., *"Why don't you think so?"* mistranslated as accusing the listener of *not* thinking something). Check every negative question, `unless`, `hardly`, `not only... but also`, and ironic retort directly against the English source.
2. **Cross-Chapter Callback & Quote Drift**
   - Search for recurring anecdotes, proverbs, mottos, and `phrase_callback` glossary entries across sessions. Confirm late chapters recall the **exact** Burmese phrasing used earlier.
3. **Omissions & Speaker Attribution**
   - Check unlabelled continuation paragraphs after speaker turns, short emotional interjections (`Ha-ha.`, `Wait.`, `I am?`), parenthetical asides, and dual-author afterwords so no line drops or drifts onto the wrong speaker.
4. **Voice Bleed & Over-Glossing**
   - Verify speaker pronouns and emotional temperature match `voice_bible.md` without bleeding into one generic voice, and remove unnecessary parenthetical English on ordinary words.

## Source-Verified Micro-Edit Protocol

1. Read the English source segment alongside the polished Burmese file.
2. Record concrete defects with exact line/segment IDs, original English snippet, current Burmese, and proposed micro-edit.
3. **Skip `human_locked` units** unless the user explicitly approves editing them.
4. Apply **minimal surgical edits** directly verified against the source — never rewrite clean passages gratuitously.
5. Re-run `pyanso_check_burmese` (`in_place: true`) on every edited file (CLI: `pyan-so check-burmese <file> --source <src> --glossary books/<slug>/glossary.yaml --in-place --json`) and confirm `status: "pass"`. Update status via `pyanso_update_unit` (`status: "reviewed"`).
