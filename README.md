# ပြန်ဆို (Pyan So) — Burmese Literary Book Translation & Publishing Plugin

> **ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်**  
> *Retelling the world's books in a Burmese voice.*

**`ပြန်ဆို (pyan-so)`** is a shareable, open-source, **strictly Burmese-only** native **Antigravity Plugin** for literary English-to-Burmese book translation and publishing. Unlike literal machine-like translation (*ဘာသာပြန်*), **ပြန်ဆို** combines voice-first editorial calibration, anti-Goodhart technical QA, lossless EPUB XHTML splicing, and print-grade Burmese typography.

---

## Key Features

- **Voice-First Calibration (`pyan-so-calibrate`):** Curated 6-archetype Myanmar literary craft library + mandatory 1-step Calibration Gate (Speaker/Pronoun Matrix + 2 contrasting ~200-word Gold Samples) before locking `voice_bible.md`.
- **Two-Pass Editorial Craft & Smart Scale-Up (`pyan-so-translate`):** Resumable `book_state.json` checkpoints with SHA-256 manual-edit detection, sequential runs for short works (`<= 3` sessions), wave-based parallel subagents for full books, typed `glossary.yaml` (`exact`, `domain_context`, `character_voice`, `phrase_callback`), and glossary-change impact tracking.
- **Adversarial Editorial Review (`pyan-so-review`):** Independent critic catching polarity flips, cross-chapter callback drift, omissions, and voice bleed using source-verified micro-edits only.
- **Dual Publishing Modes (`pyan-so-publish`):**
  - **Mode A — Lossless Original-XHTML EPUB Splice:** Preserves original images, tables, footnotes, SVGs, and internal links via JSON segment contracts (`[[t:N]]`/`[[void:N]]`), embedded Myanmar fonts, and strict XML/link validation.
  - **Mode B — Print-Grade Pyan So PDF & Clean EPUB 3:** Warm Cream `#F9F6F0` / Deep Charcoal `#1E1E1E` press palette (Dark Mode `#161618` / `#E5E2DC` in EPUB), genre accents, `Noto Sans Myanmar` Regular body + `Noto Serif Myanmar` Bold display headings, 2-pass WeasyPrint Myanmar-digit TOC, textless cover + HarfBuzz Burmese overlay, and `pdftoppm` visual QA.
- **Zero-Dependency Core + Native Hooks + Stdio MCP:** 100% Python 3.10+ stdlib across `core/`, `mcp/server.py`, `hooks/`, and `cli.py` — works cleanly even when `pyenv`/venv splits apt/brew-installed `weasyprint` from shell `python3`.

---

## Plugin Layout

```text
pyan-so/
├── plugin.json            # Native Antigravity plugin manifest
├── hooks.json             # Plugin-root lifecycle hooks (camelCase protojson)
├── mcp_config.json        # Local stdio MCP server (10 tools)
├── cli.py                 # Standalone CLI mirroring every MCP tool
├── rules/AGENTS.md        # Always-on Burmese invariants (<5 KB)
├── skills/                # 4 progressive-disclosure skills + 3 references
├── core/                  # 100% Python 3.10+ stdlib engine
├── mcp/server.py          # Stdio JSON-RPC 2.0 MCP server
├── hooks/                 # guard_human_lock, post_write_qa, workspace_context
└── tests/                 # Full unit + E2E test suite
```

## Installation

### Project-local
Place (or symlink) `pyan-so/` into `.agents/plugins/pyan-so`.

### Global
Place (or symlink) `pyan-so/` into `~/.gemini/config/plugins/pyan-so`.

## Quickstart (CLI)

```bash
python3 cli.py doctor --json
python3 cli.py inspect path/to/book.epub --json
python3 cli.py init-book books/my-book --title "Book Title" --author "Author Name" --source path/to/book.epub --json
python3 cli.py plan-work books/my-book --json
python3 cli.py check-burmese books/my-book/translated/session_01_my.md --source books/my-book/packets/session_01_source.md --glossary books/my-book/glossary.yaml --in-place --json
python3 cli.py bind-release books/my-book/release_config.yaml --qa-pngs --json
```

## Requirements (Optional for Mode B PDF)
- **Core & Mode A (EPUB splice):** Python 3.10+ stdlib only.
- **Mode B (Print-Grade PDF & Visual QA):** `weasyprint`, `poppler-utils` (`pdftoppm`), `fonts-noto-core`, `fonts-sil-padauk`, and optionally `pillow` (`PIL`).

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT © 2026 Zay Ye Htut (`ပြန်ဆို / Pyan So`)
