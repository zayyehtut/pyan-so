# Installing ပြန်ဆို (Pyan So) — Agent Runbook

This guide is designed to be read by both humans and AI coding agents (Antigravity, Claude Code, Cursor, Codex, OpenCode, Gemini CLI).

---

## 1. Source & Safety Summary

- **Repository:** `https://github.com/zayyehtut/pyan-so`
- **Runtime Core:** 100% Python 3.10+ standard library (`core/`, `mcp/server.py`, `hooks/`, `cli.py`, `install.py`).
- **Network & Telemetry:** Zero telemetry, zero analytics, zero third-party API calls inside the plugin engine. Everything runs locally on your machine.
- **Bundled Files:**
  - `plugin.json`, `hooks.json`, `mcp_config.json`, `rules/AGENTS.md` (Antigravity native plugin)
  - `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json` (Claude Code plugin marketplace)
  - `skills/` (4 progressive-disclosure skills: `pyan-so-calibrate`, `pyan-so-translate`, `pyan-so-review`, `pyan-so-publish`)
  - `core/` (pure-stdlib EPUB/PDF/QA/state/glossary/cover engine)
  - `hooks/` (`guard_human_lock.py`, `post_write_qa.py`, `workspace_context.py`)
  - `mcp/server.py` (6-tool coarse-grained local stdio JSON-RPC 2.0 MCP server)
  - `cli.py` (standalone CLI with 16 explicit subcommands including `bundle`/`unbundle`)
- **Optional Mode B System Packages (never installed automatically):** `weasyprint`, `poppler-utils` (`pdftoppm`), `fonts-noto-core`, `fonts-sil-padauk`, and optionally `pillow`.

---

## 2. Rules for AI Agents (Confirm-First Safety)

When a user pastes the Pyan So install prompt:

1. **Do NOT install anything silently.** First clone into a temporary directory (or inspect the repo) and run:
   ```bash
   python3 install.py --agent auto --scope project --dry-run --json
   ```
   (Use `--scope global` only if the user explicitly asked for a global install.)
2. **Preview before writing:** Tell the user:
   - Which agent environment was detected (`antigravity`, `claude`, `cursor`, `codex`)
   - Exact destination directories and MCP JSON file (if any) that will be created/updated
   - That the core is 100% Python stdlib with zero telemetry and includes local `hooks/` and `mcp/server.py`
   - Wait for the user's explicit **OK / confirmation**.
3. **Install & verify:** After confirmation, run the same `install.py` command **without** `--dry-run`, then verify with `python3 cli.py doctor --json`.
4. **Separate confirmation for Mode B system packages:** If `doctor --json` reports `ready_for_mode_b: false`, **do NOT run `sudo apt-get` or `brew install` automatically**. Show the OS-specific install commands from `install_hints` and ask the user for separate permission before running them (or leave Mode A / Clean EPUB 3 ready as-is).
5. **Do not run unrelated scripts** from the repository.

---

## 3. Per-Agent Installation Steps

### Antigravity (Recommended Native Plugin)
- **Via `install.py` (project-local):**
  ```bash
  git clone --depth 1 https://github.com/zayyehtut/pyan-so.git /tmp/pyan-so
  python3 /tmp/pyan-so/install.py --agent antigravity --scope project --dry-run
  python3 /tmp/pyan-so/install.py --agent antigravity --scope project
  ```
  Installs to `.agents/plugins/pyan-so/` (or `~/.gemini/config/plugins/pyan-so/` with `--scope global`).

### Claude Code
- **Via Claude Code Marketplace:**
  ```text
  /plugin marketplace add zayyehtut/pyan-so
  /plugin install pyan-so@pyan-so
  ```
- **Or via `install.py`:** Copies skills into `.claude/skills/` (or `~/.claude/skills/`), runtime into `pyan-so-runtime/`, and merges MCP into `.mcp.json` non-destructively.

### Cursor
```bash
git clone --depth 1 https://github.com/zayyehtut/pyan-so.git /tmp/pyan-so
python3 /tmp/pyan-so/install.py --agent cursor --scope project --dry-run
python3 /tmp/pyan-so/install.py --agent cursor --scope project
```
Copies skills into `.cursor/skills/` and merges MCP into `.cursor/mcp.json` non-destructively.

### `npx skills` (40+ compatible agents — skills only, use `cli.py` or `uvx` for engine)
```bash
npx skills add zayyehtut/pyan-so
```

### Standalone Python CLI (`uvx` / `pip`)
```bash
uvx --from git+https://github.com/zayyehtut/pyan-so pyan-so doctor --json
```
Or:
```bash
pip install git+https://github.com/zayyehtut/pyan-so
pyan-so doctor --json
```

---

## 4. Verification Gate

Installation is complete when:
1. `pyan-so doctor --json` (or `python3 <installed_dir>/cli.py doctor --json`) exits `0` with `"ready_for_mode_a": true`.
2. All 4 skills appear in your agent's skill list: `pyan-so-calibrate`, `pyan-so-translate`, `pyan-so-review`, `pyan-so-publish`.
3. If using MCP, `tools/list` exposes all 6 coarse-grained `pyanso_*` tools (`pyanso_doctor`, `pyanso_inspect`, `pyanso_state`, `pyanso_extract`, `pyanso_check_burmese`, `pyanso_publish`).
4. Report to the user whether Mode B (`weasyprint` + Myanmar fonts + `poppler-utils`) is ready, and offer the install commands if missing.
