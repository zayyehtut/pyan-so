---
name: pyan-so-publish
description: >-
  Use this skill to bind and finalize translated Burmese books into reader-ready
  releases: Mode A (Lossless Original-XHTML EPUB Splice preserving images, tables,
  footnotes, links, and original cover) and/or Mode B (Print-Grade Pyan So PDF
  with original cover pass-through, optical Latin scaling, 2-pass Myanmar-digit TOC,
  pdftoppm visual QA, and Clean Reflowable EPUB 3). Also covers optional Google Drive
  final-file delivery and atomic cross-VM ZIP workspace bundles.
---

# ပြန်ဆို (Pyan So) — Stage 4: Dual-Mode Publishing & Visual QA

Read [`references/burmese-typography.md`](./references/burmese-typography.md) before configuring release CSS.

## 1. Smart Mode Routing

- **Mode A — Lossless Original-XHTML EPUB Splice (`pyanso_publish`, `action: "splice_epub"`):** Best for illustrated, footnoted, tabular, or complex-layout EPUBs. Preserves original images, SVGs, tables, footnotes, internal links, and original cover while embedding Myanmar fonts and `pyan-so-my.css`.
- **Mode B — Print-Grade Pyan So PDF & Clean EPUB 3 (`pyanso_publish`, `action: "bind_release"`):** Best for crisp paperback-style Burmese PDFs and clean reflowable e-books. Strictly strips `voice_bible.md`, glossaries, `⏱` read-time lines, and `### အခန်းအနှစ်ချုပ်` editorial summaries.
- Users may build Mode A, Mode B, or **both**.

## 2. Original Cover Policy (Zero Tokens, As-Is)

- **Mode A (EPUB Splice):** Keeps the original EPUB cover untouched natively.
- **Mode B (PDF & Clean EPUB 3):**
  - Call `pyanso_extract` with `action: "cover"` (CLI: `pyan-so extract-cover <source.epub> pyan-so/<slug>/assets --json`) to save `original_cover.<ext>`.
  - Set `cover.image: assets/original_cover.<ext>` in `release_config.yaml` to embed the original cover **as-is** (no AI image generation, no text overlay).
  - If the source EPUB has no cover image, leave `cover.image: ""` to render the clean minimal typographic **ပြန်ဆို** framed cover (toggle imprint via `cover.show_imprint: false`).

## 3. Mode A Workflow (Lossless Splice)
1. Confirm every `segments/*.my.json` passes `pyanso_check_burmese` with zero `V13.placeholder_mismatch` or `V14.possible_summary` errors.
2. Optionally prepare a `toc_translations.json` mapping English TOC labels to Burmese.
3. Call `pyanso_publish` with `action: "splice_epub"` (`embed_fonts: true`, `genre` matching book collection; CLI: `pyan-so splice-epub <src> <segs> <out> --json`).
4. Confirm `validation.valid == true` and `broken_links == []` (run `epubcheck` if `pyanso_doctor` reports it installed).

## 4. Mode B Workflow (Print-Grade PDF + Clean EPUB 3)
1. Verify `release_config.yaml` sets exact Burmese metadata, genre accent (`fiction` / `literary` / `philosophy` / `psychology` / `business`), cover settings, and `parts:` ordering (no editorial metadata!).
   - Mode B supports headings, dialogue turns, narrator blocks, bullet & numbered lists, blockquotes (`>`), scene breaks (`---` / `* * *`), GFM tables (`| ... |`), and inline figures (`![alt](assets/figures/...)`).
2. Call `pyanso_publish` with `action: "bind_release"`, `build_pdf: true`, `build_epub: true`, `render_qa: true` (CLI: `pyan-so bind-release pyan-so/<slug>/release_config.yaml --qa-pngs --json`).
3. **Mandatory Visual QA Gate:**
   - Open the rendered `qa_pages/*.png` images (cover, title, copyright, TOC, first chapter opener, body spread, final page) using `view_file`.
   - Inspect for clipped Burmese vowel marks, unbalanced inline English sizing, orphan 1–2 line spillover pages, misaligned TOC digits, cramped tables/blockquotes, or stray `*` characters.
   - Fix any visual flaw in `release_config.yaml` or CSS, rebuild, and re-inspect before declaring release ready.

## 5. Optional Final Delivery (Google Drive) & Cross-VM Resume

- Keep the `pyan-so` engine 100% local and cloud-agnostic — **never** two-way sync live `book_state.json` or workspace directories to Drive (sync lag causes split-brain hash corruption).
- After local visual QA passes, **if `gdrive` is connected**, offer to upload **ONLY the final reader `.pdf` and `.epub` files** to `My Drive/pyan-so/<Book Title>/`. If `gdrive` is not connected, ask **once** whether the user wants to connect Drive or keep the files locally in `pyan-so/<slug>/release/`.
- To resume an in-progress book across ephemeral remote VMs, pack or unpack the entire workspace atomically as one ZIP file:
  - Pack: `pyanso_state` `action: "bundle"` (CLI: `pyan-so bundle pyan-so/<slug> --json`)
  - Restore: `pyanso_state` `action: "unbundle"` (CLI: `pyan-so unbundle <bundle.zip> --dest pyan-so --json`)
