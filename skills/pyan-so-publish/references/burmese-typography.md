# ပြန်ဆို (Pyan So) Burmese Typography & WeasyPrint Spec

Production rules distilled from building and visually inspecting a 276-page print-grade Burmese book with WeasyPrint 61.1 (Pango/HarfBuzz).

---

## 1. Pyan So Brand Palette & Genre Accents

| Token | Hex | Usage |
| :--- | :--- | :--- |
| **Warm Cream Paper** | `#F9F6F0` | Default PDF & Light-Mode EPUB canvas (calm, zero glare) |
| **Deep Charcoal Ink** | `#1E1E1E` | Body prose (high contrast without harsh `#000000`) |
| **Dark Mode Slate** | `#161618` | EPUB `@media (prefers-color-scheme: dark)` canvas |
| **Dark Mode Off-White** | `#E5E2DC` | EPUB Dark Mode body prose |
| **Fiction / Default Accent** | `#1F4E3D` | Deep Forest Green |
| **Literary / Philosophy Accent** | `#7A2021` | Classic Burgundy |
| **Psychology / Self-Growth Accent** | `#1D3557` | Deep Navy |
| **Business / History Accent** | `#6B4423` | Warm Brown |

## 2. Myanmar Font Pairing (Crucial)

- **Body text:** **`Noto Sans Myanmar` Regular** (`8.95pt` PDF, `line-height: 1.85–1.9`, **`text-align: left`**).
  - *Why not `Noto Serif Myanmar` Regular?* On Ubuntu `fonts-noto-core`, `Noto Serif Myanmar` Regular renders visually near-bold at body size and creates exhausting dark pages.
  - *Why never `text-align: justify`?* Burmese lacks inter-word spaces at most syllable boundaries; CSS justification creates huge awkward gaps.
- **Display headings & titles:** **`Noto Serif Myanmar` Bold** (`700`).
- **Latin brand lockup (`PYAN SO`):** Classic serif (`Liberation Serif`, `Georgia`, `serif`) with generous letter-spacing.

## 3. WeasyPrint 61.1 Gotchas & Proven Fixes

1. **`target-counter()` with custom `counter-reset` outputs `၀`:** Always use **2-pass anchor extraction** (`doc.pages` → `page.anchors`) and render a clickable **2-column HTML `<table>` TOC** with Myanmar digits (`၀–၉`).
2. **Thin `<div>` horizontal rules render as thick grey blocks:** Use `<hr style="height: 0; border: 0; border-top: 0.6pt solid #CFC9BE;" />` instead of `<div style="height: 0.6pt">`.
3. **CSS `inset: 0` is unsupported in WeasyPrint 61.1:** Use explicit `top`, `left`, `width`, `height`.
4. **Interpreter splits (`pyenv` vs `/usr/bin/python3`):** Let `core.env.find_weasyprint_python()` auto-probe and run WeasyPrint via subprocess when needed.
5. **AI image generators garble Myanmar script:** Generate **textless** cover backgrounds (using `pyanso_extract_cover` + Antigravity Nano Banana `generate_image`), analyze zone luminance/clutter via PIL (`_analyze_cover_surface`), and composite HarfBuzz vector Burmese text in WeasyPrint via `pyanso_render_cover` (`assets/cover_final.png`).
   - **Light Ink Theme** (`luminance < 135`, dark covers): `#FAF8F4` title/author, `#E5E0D8` subtitle, `#E8C99B` warm gold accent/rule/imprint.
   - **Dark Ink Theme** (`luminance >= 135`, light covers): `#1E1E1E` title/author, `#4A4640` subtitle, genre accent rule/imprint.
   - **Scrim:** `auto` applies a soft translucent dark (`rgba(16,16,18,0.52)`) or cream (`rgba(249,246,240,0.72)`) panel only when luminance std-dev indicates busy artwork; override with `cover.scrim: none|dark|light`.
   - **Imprint:** Front-cover `ပြန်ဆို` mark is subtle and ON by default (`cover.show_imprint: false` hides it on recreated covers).
6. **Mandatory `pdftoppm` inspection:** Always render cover, title, copyright, TOC, opener, body spread, and final page at 140–150 DPI and view them with `view_file` to catch 1–2 line orphan page spills.
