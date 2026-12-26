#!/usr/bin/env python3
"""Universal zero-dependency installer for ပြန်ဆို (Pyan So).

Supports Antigravity (native plugin), Claude Code (skills + MCP), Cursor
(skills + MCP), and Codex (skills), in either project or global scope.
Always preview with `--dry-run` first so users confirm destinations before writes.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.env import check_environment

PLUGIN_NAME = "pyan-so"
IGNORE_NAMES = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", "build", "dist", "*.egg-info", "*.pyc"}


def _detect_agents(project_root: Path, home: Path) -> list[str]:
    detected: list[str] = []
    checks = {
        "antigravity": (project_root / ".agents", home / ".gemini" / "config", home / ".gemini" / "antigravity"),
        "claude": (project_root / ".claude", home / ".claude"),
        "cursor": (project_root / ".cursor", home / ".cursor"),
        "codex": (project_root / ".codex", home / ".codex"),
    }
    for agent, paths in checks.items():
        if any(p.exists() for p in paths):
            detected.append(agent)
    return detected or ["antigravity"]


def _resolve_agents(raw_agent: str, project_root: Path, home: Path) -> list[str]:
    key = raw_agent.strip().lower()
    if key == "auto":
        return _detect_agents(project_root, home)
    if key == "all":
        return ["antigravity", "claude", "cursor", "codex"]
    if key in ("antigravity", "claude", "cursor", "codex"):
        return [key]
    raise ValueError(f"Unsupported agent: {raw_agent}")


def _copy_tree(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        else:
            shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache", "build", "dist", "*.egg-info"),
    )


def _merge_mcp_config(config_path: Path, server_script: Path, dry_run: bool) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if config_path.is_file():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, json.JSONDecodeError):
            existing = {}

    servers = existing.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
        existing["mcpServers"] = servers

    entry = {
        "command": "python3",
        "args": [str(server_script)],
        "env": {
            "PYANSO_PLUGIN_ROOT": str(server_script.parent.parent),
        },
    }
    action = "update_mcp" if PLUGIN_NAME in servers else "add_mcp"
    servers[PLUGIN_NAME] = entry

    if not dry_run:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {"type": action, "path": str(config_path), "server": PLUGIN_NAME}


def _plan_for_agent(agent: str, scope: str, project_root: Path, home: Path) -> dict[str, Any]:
    skill_dirs = sorted(p for p in (REPO_ROOT / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
    if agent == "antigravity":
        base = (project_root / ".agents" / "plugins" / PLUGIN_NAME) if scope == "project" else (home / ".gemini" / "config" / "plugins" / PLUGIN_NAME)
        return {
            "agent": agent,
            "scope": scope,
            "mode": "native_plugin",
            "destination": str(base),
            "skills": [s.name for s in skill_dirs],
            "mcp_config": None,  # Bundled inside native plugin/mcp_config.json
            "files_source": str(REPO_ROOT),
        }

    if agent == "claude":
        skills_base = (project_root / ".claude" / "skills") if scope == "project" else (home / ".claude" / "skills")
        runtime_dir = (project_root / ".claude" / "pyan-so-runtime") if scope == "project" else (home / ".claude" / "pyan-so-runtime")
        mcp_path = (project_root / ".mcp.json") if scope == "project" else (home / ".claude" / "mcp.json")
        return {
            "agent": agent,
            "scope": scope,
            "mode": "skills_plus_mcp",
            "destination": str(skills_base),
            "runtime_dir": str(runtime_dir),
            "skills": [s.name for s in skill_dirs],
            "mcp_config": str(mcp_path),
            "files_source": str(REPO_ROOT),
        }

    if agent == "cursor":
        skills_base = (project_root / ".cursor" / "skills") if scope == "project" else (home / ".cursor" / "skills")
        runtime_dir = (project_root / ".cursor" / "pyan-so-runtime") if scope == "project" else (home / ".cursor" / "pyan-so-runtime")
        mcp_path = (project_root / ".cursor" / "mcp.json") if scope == "project" else (home / ".cursor" / "mcp.json")
        return {
            "agent": agent,
            "scope": scope,
            "mode": "skills_plus_mcp",
            "destination": str(skills_base),
            "runtime_dir": str(runtime_dir),
            "skills": [s.name for s in skill_dirs],
            "mcp_config": str(mcp_path),
            "files_source": str(REPO_ROOT),
        }

    # codex
    skills_base = (project_root / ".codex" / "skills") if scope == "project" else (home / ".codex" / "skills")
    runtime_dir = (project_root / ".codex" / "pyan-so-runtime") if scope == "project" else (home / ".codex" / "pyan-so-runtime")
    return {
        "agent": agent,
        "scope": scope,
        "mode": "skills_plus_runtime",
        "destination": str(skills_base),
        "runtime_dir": str(runtime_dir),
        "skills": [s.name for s in skill_dirs],
        "mcp_config": None,
        "files_source": str(REPO_ROOT),
    }


def install_pyanso(
    *,
    agent: str = "auto",
    scope: str = "project",
    target_dir: str | Path | None = None,
    home_dir: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    project_root = Path(target_dir).resolve() if target_dir else Path.cwd().resolve()
    home = Path(home_dir).resolve() if home_dir else Path.home().resolve()
    agents = _resolve_agents(agent, project_root, home)

    actions: list[dict[str, Any]] = []
    plans: list[dict[str, Any]] = []
    for ag in agents:
        plan = _plan_for_agent(ag, scope, project_root, home)
        plans.append(plan)
        if plan["mode"] == "native_plugin":
            dest = Path(plan["destination"])
            actions.append({"type": "copy_plugin", "agent": ag, "path": str(dest)})
            if not dry_run:
                _copy_tree(REPO_ROOT, dest)
        else:
            skills_base = Path(plan["destination"])
            runtime_dir = Path(plan["runtime_dir"])
            for sname in plan["skills"]:
                sdest = skills_base / sname
                actions.append({"type": "copy_skill", "agent": ag, "skill": sname, "path": str(sdest)})
                if not dry_run:
                    _copy_tree(REPO_ROOT / "skills" / sname, sdest)
            actions.append({"type": "copy_runtime", "agent": ag, "path": str(runtime_dir)})
            if not dry_run:
                _copy_tree(REPO_ROOT, runtime_dir)
            if plan["mcp_config"]:
                mcp_res = _merge_mcp_config(Path(plan["mcp_config"]), runtime_dir / "mcp" / "server.py", dry_run=dry_run)
                mcp_res["agent"] = ag
                actions.append(mcp_res)

    doctor = check_environment()
    return {
        "plugin": PLUGIN_NAME,
        "version": "1.1.0",
        "dry_run": dry_run,
        "scope": scope,
        "project_root": str(project_root),
        "agents": agents,
        "plans": plans,
        "actions": actions,
        "doctor": doctor,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Universal installer for ပြန်ဆို (Pyan So)")
    parser.add_argument(
        "--agent",
        default="auto",
        choices=["auto", "antigravity", "claude", "cursor", "codex", "all"],
        help="Target AI agent environment (default: auto)",
    )
    parser.add_argument(
        "--scope",
        default="project",
        choices=["project", "global"],
        help="Install into the current project or globally (default: project)",
    )
    parser.add_argument("--target-dir", default=None, help="Override project root directory")
    parser.add_argument("--dry-run", action="store_true", help="Preview planned actions without writing files")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    result = install_pyanso(
        agent=args.agent,
        scope=args.scope,
        target_dir=args.target_dir,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    mode_lbl = "DRY RUN (no files written)" if result["dry_run"] else "INSTALLED"
    print(f"ပြန်ဆို (Pyan So) v{result['version']} — {mode_lbl}")
    print(f"Agents: {', '.join(result['agents'])} | Scope: {result['scope']}")
    for act in result["actions"]:
        print(f"  - {act['type']} ({act.get('agent', '')}): {act['path']}")
    doc = result["doctor"]
    print(f"\nDoctor: Mode A ready={doc['ready_for_mode_a']} | Mode B ready={doc['ready_for_mode_b']}")
    if doc["install_hints"]:
        print("Optional Mode B packages missing:")
        for hint in doc["install_hints"]:
            print(f"  * {hint}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
