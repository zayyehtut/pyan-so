---
name: pyan-so-publish
description: >-
  Use this skill to bind and finalize translated Burmese books into reader-ready
  releases: Mode A (Lossless Original-XHTML EPUB Splice preserving images, tables,
  footnotes, and links) and/or Mode B (Print-Grade Pyan So PDF with textless cover
  art, HarfBuzz Burmese overlay, 2-pass Myanmar-digit TOC, pdftoppm visual QA, and
  Clean Reflowable EPUB 3).
---

# ပြန်ဆို (Pyan So) — Stage 4: Dual-Mode Publishing & Visual QA

Read [`references/burmese-typography.md`](./references/burmese-typography.md) before configuring cover layout or release CSS.

## 1. Smart Mode Routing

- **Mode A — Lossless Original-XHTML EPUB Splice (`pyanso_splice_epub`):** Best for illustrated, footnoted, tabular, or complex-layout EPUBs. Preserves original images, SVGs, tables, footnotes, and internal links while embedding Myanmar fonts and `pyan-so-my.css`.
- **Mode B — Print-Grade Pyan So PDF & Clean EPUB 3 (`pyanso_bind_release`):** Best for crisp paperback-style Burmese PDFs and clean reflowable e-books. Strictly strips `voice_bible.md`, glossaries, `⏱` read-time lines, and `### အခန်းအနှစ်ချုပ်` editorial summaries.
- Users may build Mode A, Mode B, or **both**.

## 2. Mode A Workflow (Lossless Splice)
1. Confirm every `segments/*.my.json` passes `pyanso_check_burmese` with zero `V13.placeholder_mismatch` errors.
2. Optionally prepare a `toc_translations.json` mapping English TOC labels to Burmese.
3. Call `pyanso_splice_epub` (`embed_fonts: true`, `genre` matching book collection).
4. Confirm `validation.valid == true` and `broken_links == []` (run `epubcheck` if `pyanso_doctor` reports it installed).

## 3. Mode B Workflow (Print-Grade PDF + Clean EPUB 3)
1. **Cover Artwork (Never AI-Draw Burmese Text!):**
   - If using custom cover art, generate a **textless** thematic illustration (`generate_image`), save under `books/<slug>/assets/`, and set `cover.background_image` in `release_config.yaml` with `overlay_mode: auto_pil`.
   - Leave `cover.background_image` empty to render the clean minimal typographic **ပြန်ဆို** framed cover.
2. Verify `release_config.yaml` sets exact Burmese metadata, genre accent (`fiction` / `literary` / `philosophy` / `psychology` / `business`), and `parts:` ordering (no editorial metadata!).
3. Call `pyanso_bind_release` with `build_pdf: true`, `build_epub: true`, `render_qa: true`.
4. **Mandatory Visual QA Gate:**
   - Open the rendered `qa_pages/*.png` images (cover, title, copyright, TOC, first chapter opener, body spread, final page) using `view_file`.
   - Inspect for clipped Burmese vowel marks, orphan 1–2 line spillover pages, misaligned TOC digits, dark/muddy cover text contrast, or stray `*` characters.
   - Fix any visual flaw in `release_config.yaml` or CSS, rebuild, and re-inspect before declaring release ready.
