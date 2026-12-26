# ပြန်ဆို (Pyan So) — Brand Guidelines

> **ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်**  
> *Retelling the world's books in a Burmese voice.*

This document defines the visual identity for **`ပြန်ဆို (pyan-so)`** `v1.1.0` — a Burmese literary book translation and publishing studio for AI coding agents.

---

## 1. Brand Essence & Typography Craft

**Selected Direction:** **Direction B — Literary Press Serif**  
Rather than wrapping Burmese letters inside an abstract icon, the mark treats **ပြန်ဆို** itself as a bespoke literary imprint wordmark:

- **Burmese Display Basis:** `Noto Serif Myanmar Bold` (HarfBuzz-shaped via `hb-shape`, converted to pure `<path>` vector outlines with `fontTools`).
- **Custom Optical Edits:** Condensed width (`scale_x = 0.91`), tall bookplate stature (`scale_y = 1.04`), lifted `asat` (`+12` font units), and tightened optical kerning (`na: -20`, `cha: -32`).
- **Latin Companion:** Tracked uppercase `PYAN SO` in `Noto Serif Bold` (`0.36em` stacked, `0.28em` horizontal) separated by a crisp Lacquer Vermilion rule.
- **Colophon Chop & Small-Size Seal:** A classic double-hairline open-frame `ပြန် / ဆို` press stamp for colophons and print headers, paired with a dedicated solid rounded-square **Lacquer Vermilion** small-size cut (inner hairline omitted) so `16 px` and `32 px` favicons remain legible.
- **Pure Vector Delivery:** Zero `<text>` tags, zero embedded rasters, zero `<mask>` elements, baked coordinates rounded to `1` decimal place.

*Licensing note:* Master outlines are derived from SIL Open Font License (OFL) `Noto Serif Myanmar` and `Noto Serif` families and converted to static vector paths. Conduct a formal trademark search before commercial imprint registration.

---

## 2. Asset Inventory

All vector masters live in [`assets/brand/`](assets/brand/). Root [`assets/logo.png`](assets/logo.png) serves the Antigravity plugin manifest (`plugin.json`).

| File | Dimensions / Aspect | Purpose |
|---|---|---|
| [`assets/logo.png`](assets/logo.png) | `512 × 512` PNG | Antigravity plugin card & directory icon (rendered from `app-icon.svg`) |
| [`assets/brand/logo-wordmark.svg`](assets/brand/logo-wordmark.svg) | `290 × 252` (`1.15:1`) | Standalone `ပြန်ဆို` wordmark — Press Ink `#171614` on light paper |
| [`assets/brand/logo-wordmark-dark.svg`](assets/brand/logo-wordmark-dark.svg) | `290 × 252` | Reversed `ပြန်ဆို` wordmark — `#F4F0E8` on dark grounds |
| [`assets/brand/logo-wordmark-vermilion.svg`](assets/brand/logo-wordmark-vermilion.svg) | `290 × 252` | Single-colour Lacquer Vermilion `#8E2420` masthead/cover imprint |
| [`assets/brand/logo-lockup.svg`](assets/brand/logo-lockup.svg) | `299 × 253` (`1.18:1`) | Stacked bilingual masthead (`ပြန်ဆို` / vermilion rule / `PYAN SO`) |
| [`assets/brand/logo-lockup-dark.svg`](assets/brand/logo-lockup-dark.svg) | `299 × 253` | Stacked masthead reversed for dark grounds (`#E47467` rule) |
| [`assets/brand/logo-lockup-horizontal.svg`](assets/brand/logo-lockup-horizontal.svg) | `540 × 184` (`2.94:1`) | Primary navbar & README header lockup (light mode) |
| [`assets/brand/logo-lockup-horizontal-dark.svg`](assets/brand/logo-lockup-horizontal-dark.svg) | `540 × 184` | Primary navbar & README header lockup (dark mode) |
| [`assets/brand/logo-chop.svg`](assets/brand/logo-chop.svg) | `256 × 256` (`1:1`) | Double-hairline literary colophon chop — Lacquer Vermilion `#8E2420` |
| [`assets/brand/logo-chop-mono.svg`](assets/brand/logo-chop-mono.svg) | `256 × 256` | Double-hairline colophon chop — Press Ink `#171614` |
| [`assets/brand/logo-chop-white.svg`](assets/brand/logo-chop-white.svg) | `256 × 256` | Double-hairline colophon chop — `#F4F0E8` reversed |
| [`assets/brand/favicon.svg`](assets/brand/favicon.svg) | `256 × 256` | Simplified solid vermilion seal cut for `16–32 px` browser tabs |
| [`assets/brand/favicon.ico`](assets/brand/favicon.ico) | `16 / 32 / 48` ICO | Legacy browser favicon (also mirrored in `docs/`) |
| [`assets/brand/app-icon.svg`](assets/brand/app-icon.svg) | `256 × 256` | Rounded-square vermilion app tile with subtle inner hairline |
| [`assets/brand/apple-touch-icon.png`](assets/brand/apple-touch-icon.png) | `180 × 180` PNG | iOS home-screen touch icon (also mirrored in `docs/`) |

*(Note: `docs/` mirrors `favicon.svg`, `favicon.ico`, and `apple-touch-icon.png` so GitHub Pages rooted at `/docs` resolves icons locally with zero parent-directory links.)*

---

## 3. Colour System

Two ownable ink tones anchored by warm editorial paper surfaces — designed to sit cleanly beside the book engine's `GENRE_ACCENTS`.

| Token Name | Role | Light Mode | Dark Mode | Contrast |
|---|---|---|---|---|
| **Lacquer Vermilion** | Primary seal accent, rules, CTAs | `#8E2420` · `oklch(0.45 0.145 27)` | `#E47467` · `oklch(0.68 0.135 28)` | `8.08:1` on Cream (AAA) · `6.0:1` on Obsidian (AA+) |
| **Press Jade** | Secondary companion accent (success/verified, default book theme) | `#1F4E3D` · `oklch(0.38 0.068 164)` | `#72B89B` · `oklch(0.73 0.082 162)` | `8.9:1` on Cream (AAA) · `8.4:1` on Obsidian (AAA) |
| **Press Ink / Paper Ink** | Primary body & wordmark ink | `#171614` | `#F4F0E8` | `> 15:1` on respective ground |
| **Warm Cream / Obsidian Paper** | Primary page ground | `#F9F6F0` | `#161514` | — |
| **Card Surface** | Elevated panels & mockups | `#FFFFFF` | `#1F1D1B` | — |
| **Hairline Border** | Editorial rules & dividers | `#DDD6CA` | `#332F2B` | — |
| **Muted Ink** | Metadata, captions, secondary copy | `#5C564E` | `#B5AEA4` | `>= 6:1` WCAG AA+ |

**Harmonizing with `GENRE_ACCENTS`:** Published books inside `core/epub_splicer.py` keep genre-specific interior accents (`fiction`/`default`: `#1F4E3D`, `literary`/`philosophy`: `#7A2021`, `psychology`/`self-growth`: `#1D3557`, `business`/`history`: `#6B4423`). Lacquer Vermilion (`#8E2420`) represents the **Pyan So** studio umbrella across docs, badges, installer UI, and optional cover imprints.

---

## 4. Typography Pairing

| Role | Burmese Font | Latin Font | Notes |
|---|---|---|---|
| **Display / Headings** | `Noto Serif Myanmar Bold` | `Noto Serif` (`Newsreader` fallback) | Tight tracking on Latin uppercase; generous line-height (`1.45–1.58`) on Burmese |
| **Body Prose** | `Noto Sans Myanmar Regular` | `Noto Sans` (`system-ui` fallback) | Always `text-align: left` for Burmese prose; line-height `1.75–1.85` |
| **Code / CLI** | — | `JetBrains Mono` / `ui-monospace` | Used for commands, file paths, and MCP tool names |

---

## 5. Clear Space & Minimum Sizes

- **Clear space (Wordmark & Lockups):** Maintain at least **`0.5 × H`**, where `H` is the height of the **`ပြ`** glyph body, clear on all four sides.
- **Clear space (Chop & Seal):** Maintain at least **`12%`** of the tile width around the outer square edge.
- **Minimum Sizes:**
  - `logo-wordmark.svg`: **≥ 64 px** wide (digital) / **18 mm** (print).
  - `logo-lockup-horizontal.svg`: **≥ 140 px** wide (digital) / **38 mm** (print).
  - `logo-lockup.svg`: **≥ 110 px** wide.
  - `logo-chop.svg` (double-hairline frame): **≥ 36 px** square.
  - **Below 36 px (`16–32 px`):** Always switch to **`favicon.svg`** (solid rounded-square Lacquer Vermilion seal without inner hairline).

---

## 6. Book Cover & Colophon Usage

- **Front-Cover Imprint:** On generated Mode B and spliced covers, the subtle **`ပြန်ဆို`** imprint appears by default (toggle off per book via `cover.show_imprint: false` in `release_config.yaml`).
- **Adaptive Contrast & Scrim:** Cover text switches automatically between warm light ink (`#FAF8F4` / `#E8C99B`) and dark ink (`#1E1E1E` / accent) depending on the underlying artwork luminance (`text_theme: auto | light | dark`, `scrim: auto | dark | light | none`).
- **Colophon Page:** Place `logo-chop.svg` (or `logo-chop-mono.svg` for monochrome interiors) at `36–64 pt` above the publication note.
- **Never AI-draw Burmese letters:** Always generate textless cover artwork via Nano Banana and composite crisp HarfBuzz-shaped Burmese titles afterward.

---

## 7. Misuse Rules

- Do **not** stretch, compress, rotate, or add drop shadows/glows to any logo file.
- Do **not** substitute live text (`<text>`) or Zawgyi-encoded glyphs for the outlined vector wordmark.
- Do **not** use the double-hairline `logo-chop.svg` at `16 px` or `24 px` — use `favicon.svg`.
- Do **not** place light-mode Lacquer Vermilion (`#8E2420`) directly onto dark Obsidian (`#161514`); always switch to the dark-mode variant (`#E47467` accent rule + `#F4F0E8` ink).
- Do **not** place busy un-scrimmed photography directly behind the wordmark without verifying contrast.
