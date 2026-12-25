"""Environment discovery and doctor checks for ပြန်ဆို (Pyan So).

100% Python 3.10+ stdlib. Auto-probes system interpreters for optional tools
(WeasyPrint, PIL) so pyenv/venv shims never break apt/brew-installed binaries.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

CANDIDATE_PYTHONS = (
    sys.executable,
    "/usr/bin/python3",
    "/usr/local/bin/python3",
    "/opt/homebrew/bin/python3",
)

FONT_KEYS = (
    "NotoSansMyanmar-Regular.ttf",
    "NotoSansMyanmar-Bold.ttf",
    "NotoSerifMyanmar-Regular.ttf",
    "NotoSerifMyanmar-Bold.ttf",
)

FONT_FALLBACKS = {
    "NotoSansMyanmar-Regular.ttf": ("Padauk-Regular.ttf", "PadaukBook-Regular.ttf"),
    "NotoSansMyanmar-Bold.ttf": ("Padauk-Bold.ttf", "PadaukBook-Bold.ttf"),
    "NotoSerifMyanmar-Regular.ttf": ("PadaukBook-Regular.ttf", "NotoSansMyanmar-Regular.ttf"),
    "NotoSerifMyanmar-Bold.ttf": ("PadaukBook-Bold.ttf", "NotoSansMyanmar-Bold.ttf"),
}

FONT_SEARCH_DIRS = (
    Path("/usr/share/fonts/truetype/noto"),
    Path("/usr/share/fonts/truetype/padauk"),
    Path("/usr/share/fonts/noto"),
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path.home() / ".local/share/fonts",
    Path.home() / "Library/Fonts",
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts"),
)


def _dedup_pythons() -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for cand in CANDIDATE_PYTHONS:
        if not cand:
            continue
        p = Path(cand)
        if not p.exists():
            continue
        key = str(p)
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def _probe_import(python_bin: str, expr: str, timeout: int = 8) -> tuple[bool, str]:
    try:
        res = subprocess.run(
            [python_bin, "-c", expr],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode == 0:
            return True, res.stdout.strip()
        return False, res.stderr.strip()
    except (OSError, subprocess.TimeoutExpired):
        return False, ""


def find_weasyprint_python() -> tuple[str | None, str | None]:
    """Return (python_executable, weasyprint_version) or (None, None)."""
    for py in _dedup_pythons():
        ok, out = _probe_import(py, "import weasyprint; print(weasyprint.__version__)")
        if ok and out:
            return py, out.splitlines()[-1].strip()
    return None, None


def find_pil_python() -> str | None:
    """Return a Python executable that can import PIL, or None."""
    for py in _dedup_pythons():
        ok, _ = _probe_import(py, "import PIL.Image")
        if ok:
            return py
    return None


def _scan_font_files() -> dict[str, Path]:
    found: dict[str, Path] = {}
    for base in FONT_SEARCH_DIRS:
        if not base.exists():
            continue
        if base in (Path("/usr/share/fonts/truetype/noto"), Path("/usr/share/fonts/truetype/padauk")):
            for fp in base.glob("*.ttf"):
                found.setdefault(fp.name, fp)
        else:
            for pattern in ("*Myanmar*.ttf", "*Myanmar*.otf", "*Padauk*.ttf"):
                for fp in base.rglob(pattern):
                    found.setdefault(fp.name, fp)
    fc_list = shutil.which("fc-list")
    if fc_list:
        try:
            res = subprocess.run(
                [fc_list, ":lang=my", "file"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    raw = line.split(":", 1)[0].strip()
                    if raw:
                        fp = Path(raw)
                        if fp.exists():
                            found.setdefault(fp.name, fp)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return found


def find_myanmar_fonts() -> dict[str, str]:
    """Discover Noto Sans/Serif Myanmar font files (with Padauk fallbacks)."""
    catalog = _scan_font_files()
    resolved: dict[str, str] = {}
    for target in FONT_KEYS:
        if target in catalog:
            resolved[target] = str(catalog[target])
            continue
        for fb in FONT_FALLBACKS.get(target, ()):
            if fb in catalog:
                resolved[target] = str(catalog[fb])
                break
    return resolved


def check_environment() -> dict[str, Any]:
    """Inspect runtime capabilities for Mode A (EPUB splice) and Mode B (PDF/EPUB 3)."""
    wp_py, wp_ver = find_weasyprint_python()
    wp_cli = shutil.which("weasyprint")
    pil_py = find_pil_python()
    pdftoppm = shutil.which("pdftoppm")
    epubcheck = shutil.which("epubcheck")
    fonts = find_myanmar_fonts()

    has_body_font = "NotoSansMyanmar-Regular.ttf" in fonts
    has_weasyprint = bool(wp_py or wp_cli)

    hints: list[str] = []
    if not has_weasyprint:
        hints.append("Install WeasyPrint (e.g. `sudo apt-get install weasyprint` or `brew install weasyprint`) for Mode B PDF binding.")
    if not pdftoppm:
        hints.append("Install poppler-utils (`sudo apt-get install poppler-utils`) for `pdftoppm` visual QA.")
    if not has_body_font:
        hints.append("Install Myanmar Unicode fonts (`sudo apt-get install fonts-noto-core fonts-sil-padauk`).")
    if not pil_py:
        hints.append("Install Pillow (`pip install pillow` or `sudo apt-get install python3-pil`) for automatic cover region detection.")

    return {
        "python_executable": sys.executable,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "weasyprint_python": wp_py,
        "weasyprint_version": wp_ver,
        "weasyprint_cli": wp_cli,
        "pil_python": pil_py,
        "pdftoppm": pdftoppm,
        "epubcheck": epubcheck,
        "fonts": fonts,
        "ready_for_mode_a": True,
        "ready_for_mode_b": bool(has_weasyprint and has_body_font),
        "install_hints": hints,
    }
