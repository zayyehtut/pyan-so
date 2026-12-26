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

## 2. Per-Book Cover Choice Gate (Before Binding Mode A or Mode B)

Always **ask the user** which cover style to use for this book before finalizing:

1. **Faithful Recreation (Antigravity Nano Banana):**
   - Call `pyanso_extract_cover` on the source EPUB (CLI: `pyan-so extract-cover <source.epub> books/<slug>/assets --json`) to save `original_cover.<ext>` and generate luminance/palette analysis + `recreation_brief`.
   - Inspect `original_cover.<ext>` with `view_file`.
   - Call Antigravity's native `generate_image` (Nano Banana) passing `ImagePaths: [original_cover_path]` and `AspectRatio: recommended_aspect_ratio`, using `recreation_brief.faithful_prompt` so the art is **completely textless** with a clean open zone for Burmese typography.
   - Save the generated image to `books/<slug>/assets/cover_bg.png` and set `cover.background_image: assets/cover_bg.png` in `release_config.yaml`.
2. **Reimagined Literary Edition (Antigravity Nano Banana):**
   - Generate fresh **textless** editorial artwork via `generate_image` using `recreation_brief.reimagined_prompt` (inspired by mood/palette, no literal text or logos).
   - Save to `books/<slug>/assets/cover_bg.png` and set `cover.background_image: assets/cover_bg.png`.
3. **Minimal Typographic Cover (No AI — default fallback outside Antigravity):**
   - Leave `cover.background_image: ""` to render the clean minimal typographic **ပြန်ဆို** framed cover.

### Composite & Visually Verify Burmese Cover (`cover_final.png`)
- **Never ask an AI image generator to draw Burmese text.**
- Configure optional `cover` keys in `release_config.yaml`:
  - `overlay_mode`: `auto_pil` (lowest-clutter open zone) | `top` | `centered` | `lower_third`
  - `text_theme`: `auto` (light ink `#FAF8F4` on dark covers, charcoal `#1E1E1E` on light covers) | `light` | `dark`
  - `scrim`: `auto` (adds soft translucent backing only when background clutter is high) | `dark` | `light` | `none`
  - `show_imprint`: `true` (default subtle `ပြန်ဆို` front-cover mark; set `false` to hide on the front cover)
- Call `pyanso_render_cover` (CLI: `pyan-so render-cover books/<slug>/release_config.yaml --json`) to produce persistent `books/<slug>/assets/cover_final.png`.
- Open `assets/cover_final.png` with `view_file` and verify crisp HarfBuzz Myanmar shaping, strong contrast, balanced placement, and zero clipped vowel marks before embedding into Mode A/B.

## 3. Mode A Workflow (Lossless Splice)
1. Confirm every `segments/*.my.json` passes `pyanso_check_burmese` with zero `V13.placeholder_mismatch` errors.
2. Optionally prepare a `toc_translations.json` mapping English TOC labels to Burmese.
3. Call `pyanso_splice_epub` (`embed_fonts: true`, `genre` matching book collection, optional `cover_image: "books/<slug>/assets/cover_final.png"`; CLI: `pyan-so splice-epub <src> <segs> <out> --cover-image books/<slug>/assets/cover_final.png --json`).
4. Confirm `validation.valid == true` and `broken_links == []` (run `epubcheck` if `pyanso_doctor` reports it installed).

## 4. Mode B Workflow (Print-Grade PDF + Clean EPUB 3)
1. Verify `release_config.yaml` sets exact Burmese metadata, genre accent (`fiction` / `literary` / `philosophy` / `psychology` / `business`), cover settings, and `parts:` ordering (no editorial metadata!).
   - Mode B supports headings, dialogue turns, narrator blocks, bullet & numbered lists, blockquotes (`>`), scene breaks (`---` / `* * *`), GFM tables (`| ... |`), and inline figures (`![alt](assets/figures/...)`).
2. Call `pyanso_bind_release` with `build_pdf: true`, `build_epub: true`, `render_qa: true` (CLI: `pyan-so bind-release books/<slug>/release_config.yaml --qa-pngs --json`).
3. **Mandatory Visual QA Gate:**
   - Open the rendered `qa_pages/*.png` images (cover, title, copyright, TOC, first chapter opener, body spread, final page) using `view_file`.
   - Inspect for clipped Burmese vowel marks, orphan 1–2 line spillover pages, misaligned TOC digits, dark/muddy cover text contrast, cramped tables/blockquotes, or stray `*` characters.
   - Fix any visual flaw in `release_config.yaml` or CSS, rebuild, and re-inspect before declaring release ready.
