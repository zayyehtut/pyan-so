<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/logo-lockup-horizontal-dark.svg">
    <img src="assets/brand/logo-lockup-horizontal.svg" alt="ပြန်ဆို (Pyan So)" height="68">
  </picture>
</p>

<p align="center">
  <strong>ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်</strong><br>
  <em>Retelling the world's books in a Burmese voice.</em>
</p>

<p align="center">
  <a href="https://zayyehtut.github.io/pyan-so/"><strong>1-Click Installer</strong></a> ·
  <a href="https://cursor.com/link/prompt?text=Install%20%E1%80%95%E1%80%BC%E1%80%94%E1%80%BA%E1%80%86%E1%80%AD%E1%80%AF%20%28Pyan%20So%29%20for%20my%20current%20AI%20agent%20by%20reading%20https%3A%2F%2Fraw.githubusercontent.com%2Fzayyehtut%2Fpyan-so%2Fmain%2FINSTALL.md%20first.%20Preview%20what%20will%20be%20installed%20with%20install.py%20--agent%20auto%20--scope%20project%20--dry-run%20--json%20and%20ask%20for%20my%20OK%20before%20writing%20files%20or%20installing%20optional%20Mode%20B%20system%20packages."><strong>Open in Cursor</strong></a> ·
  <a href="INSTALL.md">Agent Runbook</a> ·
  <a href="BRAND.md">Brand Guidelines</a> ·
  <a href="LICENSE">MIT License</a>
</p>

---

**`ပြန်ဆို (pyan-so)`** `v1.1.0` is an open-source, **strictly Burmese-only** book translation and publishing studio for AI coding agents (**Antigravity**, **Claude Code**, **Cursor**, **Codex**, and any `npx skills`-compatible agent). Unlike literal machine-like translation (*ဘာသာပြန်*), **ပြန်ဆို** combines voice-first editorial calibration, anti-Goodhart technical QA, hybrid Nano Banana + HarfBuzz cover recreation, lossless EPUB XHTML splicing, and print-grade Burmese typography.

---

## Install with Your AI Agent (Copy Prompt)

Copy this prompt into **Antigravity**, **Claude Code**, **Cursor**, or **Codex** (use the [1-Click Installer](https://zayyehtut.github.io/pyan-so/) page for `antigravity://` and `claude-cli://` launch buttons — GitHub README strips custom URI schemes):

```text
Install ပြန်ဆို (Pyan So) for my current AI agent by reading https://raw.githubusercontent.com/zayyehtut/pyan-so/main/INSTALL.md first. Preview what will be installed with install.py --agent auto --scope project --dry-run --json and ask for my OK before writing files or installing optional Mode B system packages.
```

> **Confirm-first safety:** `install.py` previews every destination before writing, core runtime is 100% Python 3.10+ stdlib with zero telemetry, and optional Mode B system packages (`weasyprint`, Myanmar fonts, `poppler-utils`) always ask for separate permission.

### Direct Install Options

| Environment | Command |
|---|---|
| **Antigravity (Native Plugin)** | `git clone --depth 1 https://github.com/zayyehtut/pyan-so.git /tmp/pyan-so && python3 /tmp/pyan-so/install.py --agent antigravity --scope project` |
| **Claude Code Marketplace** | `/plugin marketplace add zayyehtut/pyan-so` then `/plugin install pyan-so@pyan-so` |
| **Cursor** | Click **Open in Cursor** above, or run `python3 /tmp/pyan-so/install.py --agent cursor --scope project` |
| **40+ Agents (Skills only)** | `npx skills add zayyehtut/pyan-so` *(pair with `cli.py` or `uvx` for the engine)* |
| **Standalone CLI (`uvx` / `pip`)** | `uvx --from git+https://github.com/zayyehtut/pyan-so pyan-so doctor --json` |

Full step-by-step instructions and safety rules live in [`INSTALL.md`](INSTALL.md).

---

## Key Features (`v1.1.0`)

- **Voice-First Calibration (`pyan-so-calibrate`):** Curated 6-archetype Myanmar literary craft library + mandatory 1-step Calibration Gate (Speaker/Pronoun Matrix + 2 contrasting ~200-word Gold Samples) before locking `voice_bible.md` via `lock-voice-bible`.
- **Two-Pass Editorial Craft & Atomic State (`pyan-so-translate`):** Resumable `book_state.json` checkpoints with SHA-256 manual-edit detection (`update-unit`, `lock-unit`), sequential runs for short works (`<= 3` sessions), wave-based parallel subagents for full books, typed `glossary.yaml`, and glossary-change impact tracking.
- **Adversarial Editorial Review (`pyan-so-review`):** Independent critic catching polarity flips, cross-chapter callback drift, omissions, and voice bleed using source-verified micro-edits only.
- **Dual Publishing Modes (`pyan-so-publish`):**
  - **Mode A — Lossless Original-XHTML EPUB Splice:** Preserves original images, tables, footnotes, SVGs, and internal links via JSON segment contracts (`[[t:N]]`/`[[void:N]]`), embedded Myanmar fonts, strict XML/link validation, and optional cover image replacement.
  - **Mode B — Print-Grade Pyan So PDF & Clean EPUB 3:** Warm Cream `#F9F6F0` / Deep Charcoal `#1E1E1E` press palette (Dark Mode `#161618` / `#E5E2DC` in EPUB), genre accents, `Noto Sans Myanmar` Regular body + `Noto Serif Myanmar` Bold headings, rich Markdown (`>`, ordered lists, `---` / `* * *` scene breaks, GFM pipe tables), automatic EPUB inline figure extraction, 2-pass WeasyPrint Myanmar-digit TOC, and `pdftoppm` visual QA.
- **Hybrid Book Cover Recreation (Antigravity + HarfBuzz):** Never asks an image model to spell Burmese script. Generates textless artwork via Antigravity Nano Banana (`generate_image`) and composites crisp HarfBuzz-shaped Burmese titles with adaptive light/dark ink, smart scrim, and a toggleable `ပြန်ဆို` imprint (`cover.show_imprint: false`). Includes a per-book 3-choice gate (Faithful Recreation / Reimagined Pyan So / Minimal Typographic fallback for non-Antigravity agents).
- **Zero-Dependency Core + 15 MCP Tools + Hooks:** 100% Python 3.10+ stdlib across `core/`, `mcp/server.py`, `hooks/`, `cli.py`, and `install.py` — works cleanly even when `pyenv`/venv splits apt/brew-installed `weasyprint` from shell `python3`.

---

## Plugin Layout

```text
pyan-so/
├── plugin.json            # Native Antigravity plugin manifest (v1.1.0)
├── hooks.json             # Plugin-root lifecycle hooks (camelCase protojson)
├── mcp_config.json        # Local stdio MCP server config (15 tools)
├── .claude-plugin/        # Claude Code plugin & marketplace manifests
├── .mcp.json              # Portable MCP server config (Claude Code / Cursor)
├── pyproject.toml         # Zero-dependency package & CLI entrypoints
├── install.py             # Confirm-first cross-agent installer (--dry-run)
├── cli.py                 # Standalone CLI mirroring all 15 MCP tools
├── INSTALL.md             # Safe agent installation runbook
├── BRAND.md               # Literary Press Serif brand guidelines & palette
├── assets/
│   ├── logo.png           # 512×512 Lacquer Vermilion plugin icon
│   └── brand/             # 12 pure-vector SVGs + favicon.ico + apple-touch-icon
├── docs/                  # Zero-build bilingual 1-click installer (GitHub Pages)
├── rules/AGENTS.md        # Always-on Burmese invariants (<5 KB)
├── skills/                # 4 progressive-disclosure skills + 3 references
├── core/                  # 100% Python 3.10+ stdlib engine
├── mcp/server.py          # Stdio JSON-RPC 2.0 MCP server (15 pyanso_* tools)
├── hooks/                 # guard_human_lock, post_write_qa, workspace_context
└── tests/                 # Full unit + E2E test suite (27 tests)
```

---

## Quickstart (CLI)

```bash
python3 cli.py doctor --json
python3 cli.py inspect path/to/book.epub --json
python3 cli.py init-book books/my-book --title "Book Title" --author "Author Name" --source path/to/book.epub --json
python3 cli.py plan-work books/my-book --json
python3 cli.py extract-cover path/to/book.epub --out-dir books/my-book/assets/cover --json
python3 cli.py check-burmese books/my-book/translated/session_01_my.md --source books/my-book/packets/session_01_source.md --glossary books/my-book/glossary.yaml --in-place --json
python3 cli.py render-cover books/my-book/release_config.yaml --json
python3 cli.py bind-release books/my-book/release_config.yaml --qa-pngs --json
```

## Requirements (Optional for Mode B PDF)

- **Core, Mode A (EPUB splice) & Clean EPUB 3:** Python 3.10+ stdlib only.
- **Mode B (Print-Grade PDF, Cover Rendering & Visual QA):** `weasyprint`, `poppler-utils` (`pdftoppm`), `fonts-noto-core`, `fonts-sil-padauk`, and optionally `pillow` (`PIL`).

## Running Tests

```bash
python3 -W default -m unittest discover -s tests -v
```

## License

MIT © 2026 Zay Ye Htut (`ပြန်ဆို / Pyan So`)
