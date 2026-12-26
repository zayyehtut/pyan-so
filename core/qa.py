"""Objective Burmese script & structural QA for ပြန်ဆို (Pyan So).

Design principle (anti-Goodhart):
- Hard fails catch ONLY objective technical defects:
  V1.zawgyi, V11.zawgyi_zero (FIXED: never flags legitimate doubled `ဝဝ`),
  V8.untranslated_block, V12.stray_asterisk, V13.placeholder_mismatch.
- Speaker-turn parity checks ensure dialogue books never drop/merge turns.
- Typed glossary checks respect `exact`, `phrase_callback`, `domain_context`,
  and `character_voice`.
- Style counts are informational `telemetry` ONLY — ZERO numeric blocking score!
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from core.glossary import load_glossary, slice_active_glossary

MY_LETTER = "\u1000-\u103F"
MY_DEPENDENT = "\u102B-\u103E"

ZAWGYI_ONLY_RE = re.compile(r"[\u1060-\u107C\u1085-\u1097]")
# FIXED regex: requires at least one Myanmar digit (U+1040-U+1049) adjacent to ဝ (U+101D),
# so legitimate doubled letter `ဝဝ` (\u101D\u101D) NEVER false-positives.
ZAWGYI_ZERO_RE = re.compile(r"(?:[\u1040-\u1049]\u101D|\u101D[\u1040-\u1049])")

SPLIT_PARTICLES = (
    "ပါတယ်", "ပေမဲ့", "တယ်", "နော်", "ပေါ့", "လား", "ပါ", "လေ", "လဲ",
)

# Informational telemetry only (never fail, never scored)
THUMA_RE = re.compile(r"(?<![\u1000-\u103F])သူမ(?![\u102B-\u103E]|တူ)")
THIN_RE = re.compile(
    r"(?<![\u1000-\u103F])သင်(?:ဟာ|က|တို့|လည်း)?(?=[\s။၊]|$)"
    r"|(?<![\u1000-\u103F])သင့်(?:ရဲ့|ကို|ဆီ|အတွက်|မှာ|အနေနဲ့)"
)
HMU_WORD_RE = re.compile(r"[^\s။၊“”\"()]+မှု[^\s။၊“”\"()]*")
HAA_TOPIC_RE = re.compile(r"ဟာ(?=\s)")
COPULA_BLOAT_RE = re.compile(r"(?:တာပဲ|မှာ|တာ)\s*ဖြစ်ပါတယ်")

# Dialogue turn patterns
SRC_TURN_RE = re.compile(r"^[A-Z][A-Z ]{1,20}:\s*\S")
MY_TURN_RE = re.compile(r"^\*\*[^*]+\*\*\s*[—\-:]\s*\S")

# Placeholder grammar for Mode A lossless XHTML segment JSON
PLACEHOLDER_RE = re.compile(r"\[\[(t|\/t|void):(\d+)\]\]")


def _mask_code_and_urls(line: str) -> tuple[str, list[str]]:
    tokens: list[str] = []

    def _stash(m: re.Match[str]) -> str:
        idx = len(tokens)
        tokens.append(m.group(0))
        return f"\x00PH{idx}\x00"

    masked = re.sub(r"`[^`]+`|https?://\S+|\$\$?[^$]+\$\$?|\[\[(?:t|/t|void):\d+\]\]", _stash, line)
    return masked, tokens


def _unmask(line: str, tokens: list[str]) -> str:
    for idx, tok in enumerate(tokens):
        line = line.replace(f"\x00PH{idx}\x00", tok)
    return line


def normalize_burmese_line(line: str) -> tuple[str, list[str]]:
    """Apply safe deterministic Burmese orthography & spacing fixes."""
    fixes: list[str] = []
    orig = line
    s = unicodedata.normalize("NFC", line)
    if s != orig:
        fixes.append("unicode_nfc")

    masked, tokens = _mask_code_and_urls(s)

    # ရှ without asat (U+101B U+103A U+103E -> U+101B U+103E)
    new = masked.replace("\u101b\u103a\u103e", "\u101b\u103e")
    if new != masked:
        fixes.append("sha_asat")
        masked = new

    # Particle `နော့` -> `နော်` (avoiding `အနော့` etc.)
    new = re.sub(r"(?<!အ)နော့(?=[\s။၊?!“”\"'\u201d]|$)", "နော်", masked)
    if new != masked:
        fixes.append("naw_spelling")
        masked = new

    # Space before Myanmar sentence/clause punctuation
    new = re.sub(r"[ \t]+([။၊])", r"\1", masked)
    if new != masked:
        fixes.append("space_before_my_punct")
        masked = new

    # Doubled Myanmar punctuation
    new = re.sub(r"။{2,}", "။", masked)
    new = re.sub(r"၊{2,}", "၊", new)
    if new != masked:
        fixes.append("doubled_my_punct")
        masked = new

    # ASCII period directly after Myanmar letter/digit
    new = re.sub(rf"([{MY_LETTER}{MY_DEPENDENT}\u1040-\u1049])\.(?=\s|$)", r"\1။", masked)
    if new != masked:
        fixes.append("ascii_period_after_my")
        masked = new

    # Reattach common split final particles
    for pt in SPLIT_PARTICLES:
        pat = re.compile(rf"([{MY_LETTER}{MY_DEPENDENT}])[ \t]+({re.escape(pt)})(?=[\s။၊?!“”\"'\u201d]|$)")
        new = pat.sub(r"\1\2", masked)
        if new != masked:
            fixes.append(f"split_particle:{pt}")
            masked = new

    # Ensure spacing between embedded Latin word and Myanmar letters
    new = re.sub(rf"([A-Za-z0-9])([{MY_LETTER}])", r"\1 \2", masked)
    new = re.sub(rf"([{MY_LETTER}{MY_DEPENDENT}])([A-Za-z])", r"\1 \2", new)
    if new != masked:
        fixes.append("latin_my_spacing")
        masked = new

    return _unmask(masked, tokens), fixes


def has_unbalanced_asterisks(line: str) -> bool:
    """Detect stray/unbalanced Markdown emphasis `*` outside code/URLs."""
    s = line.strip()
    if not s or s.startswith("#") or re.match(r"^\*\s+\S", s):
        return False
    # Strip fenced/inline code & URLs
    masked, _ = _mask_code_and_urls(s)
    # Remove list bullet marker at line start (`* item`)
    masked = re.sub(r"^\*\s+", "", masked)
    # Strip valid inline ***x***, **x**, *x*
    prev = None
    while prev != masked:
        prev = masked
        masked = re.sub(r"\*\*\*([^*]+?)\*\*\*", r"\1", masked)
        masked = re.sub(r"\*\*([^*]+?)\*\*", r"\1", masked)
        masked = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"\1", masked)
    return "*" in masked


def validate_placeholders(source_text: str, target_text: str) -> list[str]:
    """Verify balanced & exact-set Mode A inline placeholders (`[[t:N]]`, `[[/t:N]]`, `[[void:N]]`)."""
    errors: list[str] = []
    src_tokens = [(m.group(1), m.group(2)) for m in PLACEHOLDER_RE.finditer(source_text)]
    tgt_tokens = [(m.group(1), m.group(2)) for m in PLACEHOLDER_RE.finditer(target_text)]

    if Counter(src_tokens) != Counter(tgt_tokens):
        missing = Counter(src_tokens) - Counter(tgt_tokens)
        extra = Counter(tgt_tokens) - Counter(src_tokens)
        if missing:
            errors.append("missing=" + ",".join(f"[[{k}:{v}]]" for (k, v) in sorted(missing)))
        if extra:
            errors.append("extra=" + ",".join(f"[[{k}:{v}]]" for (k, v) in sorted(extra)))

    # Validate proper nesting of [[t:N]] ... [[/t:N]] in target
    stack: list[str] = []
    for kind, tid in tgt_tokens:
        if kind == "t":
            stack.append(tid)
        elif kind == "/t":
            if not stack or stack[-1] != tid:
                errors.append(f"unbalanced_close=[[/t:{tid}]]")
                break
            stack.pop()
    if stack:
        errors.append("unclosed=" + ",".join(f"[[t:{tid}]]" for tid in stack))
    return errors


def _count_turns_in_text(text: str, pat: re.Pattern[str]) -> int:
    count = 0
    for ln in text.splitlines():
        s = ln.strip()
        if pat.match(s):
            count += 1
    return count


def _count_burmese_terms(burmese_text: str, entry: dict[str, Any]) -> bool:
    my = entry["burmese"].strip()
    # Allow comma/slash-separated acceptable variants
    variants = [v.strip() for v in re.split(r"[/|]", my) if v.strip()]
    return any(v in burmese_text for v in variants)


def _strip_non_prose_for_summary_check(text: str) -> tuple[int, int]:
    """Return (non_ws_char_count, prose_paragraph_count) excluding headings, code, and metadata."""
    in_fence = False
    prose_chars = 0
    paragraphs = 0
    in_para = False

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            in_para = False
            continue
        if in_fence:
            continue
        if s.startswith("### အခန်းအနှစ်ချုပ်"):
            break
        if not s:
            in_para = False
            continue
        if (
            s.startswith(("#", "⏱", "<!--"))
            or re.fullmatch(r"(?:-{3,}|\*{3,}|\*(?:\s+\*){2,})", s)
            or re.fullmatch(r"!\[[^\]]*\]\([^)]+\)", s)
        ):
            in_para = False
            continue
        prose_chars += len(re.sub(r"\s+", "", s))
        if not in_para:
            paragraphs += 1
            in_para = True

    return prose_chars, paragraphs


def evaluate_anti_summary(source_text: str, burmese_text: str) -> dict[str, Any] | None:
    """Detect silent late-chapter AI summarization via char-length and paragraph parity."""
    if not source_text:
        return None
    src_chars, src_paras = _strip_non_prose_for_summary_check(source_text)
    if src_chars < 400:
        return None
    my_chars, my_paras = _strip_non_prose_for_summary_check(burmese_text)
    char_ratio = round(my_chars / src_chars, 3)
    para_ratio = round(my_paras / src_paras, 3) if src_paras > 0 else 1.0

    char_fail = char_ratio < 0.62
    para_fail = (src_paras >= 6) and (para_ratio < 0.70)
    para_warn = (src_paras >= 6) and (0.70 <= para_ratio < 0.85)
    status = "fail" if (char_fail or para_fail) else ("warn" if para_warn else "ok")

    return {
        "source_chars": src_chars,
        "burmese_chars": my_chars,
        "char_ratio": char_ratio,
        "source_paragraphs": src_paras,
        "burmese_paragraphs": my_paras,
        "paragraph_ratio": para_ratio,
        "status": status,
    }


def check_burmese_text(
    text: str,
    *,
    source_text: str = "",
    glossary_entries: list[dict[str, Any]] | None = None,
    auto_fix: bool = False,
) -> tuple[str, dict[str, Any]]:
    """Run objective Burmese QA checks on Markdown/prose text (no numeric score gate)."""
    in_fence = False
    fixed_lines: list[str] = []
    all_fixes: list[str] = []
    hard_fails: list[dict[str, Any]] = []

    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            fixed_lines.append(line)
            continue
        if in_fence:
            fixed_lines.append(line)
            continue

        cur = line
        if auto_fix:
            cur, lfixes = normalize_burmese_line(cur)
            if lfixes:
                all_fixes.extend(f"L{lineno}:{fx}" for fx in lfixes)
        fixed_lines.append(cur)

        # V1.zawgyi
        zm = ZAWGYI_ONLY_RE.search(cur)
        if zm:
            hard_fails.append({
                "rule": "V1.zawgyi",
                "line": lineno,
                "excerpt": cur[max(0, zm.start() - 8) : zm.end() + 8],
            })

        # V11.zawgyi_zero (fixed: never flags doubled `ဝဝ`)
        for dm in ZAWGYI_ZERO_RE.finditer(cur):
            hard_fails.append({
                "rule": "V11.zawgyi_zero",
                "line": lineno,
                "excerpt": dm.group(0),
            })

        # V8.untranslated_block (skip headings, URLs, metadata lines)
        if not stripped.startswith(("#", "|", "⏱", "<!--", "---", "```")):
            masked, _ = _mask_code_and_urls(stripped)
            ascii_words = re.findall(r"[A-Za-z]{2,}", masked)
            has_my = bool(re.search(f"[{MY_LETTER}]", masked))
            if len(ascii_words) >= 25 and not has_my:
                hard_fails.append({
                    "rule": "V8.untranslated_block",
                    "line": lineno,
                    "excerpt": stripped[:80],
                })

        # V12.stray_asterisk
        if (
            not stripped.startswith(("---", "***"))
            and not re.fullmatch(r"\*(?:\s+\*){2,}", stripped)
            and has_unbalanced_asterisks(cur)
        ):
            hard_fails.append({
                "rule": "V12.stray_asterisk",
                "line": lineno,
                "excerpt": stripped[:80],
            })

    out_text = "\n".join(fixed_lines)
    if text.endswith("\n") and not out_text.endswith("\n"):
        out_text += "\n"

    # Speaker-turn parity check (dialogue books)
    turn_parity: dict[str, Any] | None = None
    if source_text:
        src_turns = _count_turns_in_text(source_text, SRC_TURN_RE)
        my_turns = _count_turns_in_text(out_text, MY_TURN_RE)
        if src_turns > 0:
            turn_parity = {
                "source_turns": src_turns,
                "burmese_turns": my_turns,
                "match": src_turns == my_turns,
            }

    # Typed glossary audit
    glossary_warnings: list[dict[str, Any]] = []
    if glossary_entries:
        active = slice_active_glossary(glossary_entries, source_text) if source_text else glossary_entries
        for entry in active:
            gtype = entry.get("type", "exact")
            if gtype in ("exact", "phrase_callback", "domain_context"):
                if not _count_burmese_terms(out_text, entry):
                    glossary_warnings.append({
                        "rule": f"GLOSSARY.{gtype}_missing",
                        "term": entry["term"],
                        "expected": entry["burmese"],
                        "severity": "warn" if gtype == "domain_context" else "review",
                    })

    # Deterministic V14 Anti-Summary Guard (catches silent late-chapter condensation)
    anti_summary = evaluate_anti_summary(source_text, out_text) if source_text else None
    if anti_summary:
        if anti_summary["char_ratio"] < 0.62:
            hard_fails.append({
                "rule": "V14.possible_summary",
                "line": 1,
                "excerpt": f"burmese/source char_ratio={anti_summary['char_ratio']:.2f} (<0.62); possible silent summarization",
            })
        if anti_summary["source_paragraphs"] >= 6 and anti_summary["paragraph_ratio"] < 0.70:
            hard_fails.append({
                "rule": "V14.paragraph_drop",
                "line": 1,
                "excerpt": f"paragraphs {anti_summary['burmese_paragraphs']}/{anti_summary['source_paragraphs']} (ratio={anti_summary['paragraph_ratio']:.2f} <0.70)",
            })

    # Informational telemetry ONLY (zero blocking score!)
    telemetry = {
        "hmu_count": len(HMU_WORD_RE.findall(out_text)),
        "haa_count": len(HAA_TOPIC_RE.findall(out_text)),
        "copula_bloat_count": len(COPULA_BLOAT_RE.findall(out_text)),
        "thuma_count": len(THUMA_RE.findall(out_text)),
        "thin_count": len(THIN_RE.findall(out_text)),
    }

    status = "pass" if not hard_fails and (turn_parity is None or turn_parity["match"]) else "fail"
    report = {
        "status": status,
        "hard_fails": hard_fails,
        "fixes": all_fixes,
        "turn_parity": turn_parity,
        "anti_summary": anti_summary,
        "glossary_warnings": glossary_warnings,
        "telemetry": telemetry,
    }
    return out_text, report


def check_segment_json(
    target_json_path: str | Path,
    source_json_path: str | Path | None = None,
    *,
    glossary_entries: list[dict[str, Any]] | None = None,
    in_place: bool = False,
) -> dict[str, Any]:
    """Validate Mode A segment translation JSON (`*.my.json`) against its source manifest."""
    tpath = Path(target_json_path)
    tdata = json.loads(tpath.read_text(encoding="utf-8"))
    tsegs: list[dict[str, Any]] = tdata.get("segments", [])

    src_map: dict[str, dict[str, Any]] = {}
    if source_json_path and Path(source_json_path).is_file():
        sdata = json.loads(Path(source_json_path).read_text(encoding="utf-8"))
        for s in sdata.get("segments", []):
            src_map[str(s.get("id"))] = s

    hard_fails: list[dict[str, Any]] = []
    all_fixes: list[str] = []
    joined_my: list[str] = []
    joined_src: list[str] = []

    changed = False
    for seg in tsegs:
        sid = str(seg.get("id", ""))
        raw_my = str(seg.get("burmese", seg.get("text", "")))
        if in_place:
            fixed_my, lfixes = normalize_burmese_line(raw_my)
            if fixed_my != raw_my:
                changed = True
                if "burmese" in seg:
                    seg["burmese"] = fixed_my
                else:
                    seg["text"] = fixed_my
                all_fixes.extend(f"{sid}:{fx}" for fx in lfixes)
            raw_my = fixed_my

        joined_my.append(raw_my)
        zm = ZAWGYI_ONLY_RE.search(raw_my)
        if zm:
            hard_fails.append({"rule": "V1.zawgyi", "segment": sid, "excerpt": zm.group(0)})
        for dm in ZAWGYI_ZERO_RE.finditer(raw_my):
            hard_fails.append({"rule": "V11.zawgyi_zero", "segment": sid, "excerpt": dm.group(0)})

        if sid in src_map:
            src_text = str(src_map[sid].get("text", ""))
            joined_src.append(src_text)
            ph_errs = validate_placeholders(src_text, raw_my)
            if ph_errs:
                hard_fails.append({
                    "rule": "V13.placeholder_mismatch",
                    "segment": sid,
                    "excerpt": "; ".join(ph_errs),
                })

    if in_place and changed:
        tpath.write_text(json.dumps(tdata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    missing_ids = [sid for sid in src_map if sid not in {str(s.get("id")) for s in tsegs}]
    if missing_ids:
        hard_fails.append({
            "rule": "V13.missing_segments",
            "segment": missing_ids[0],
            "excerpt": f"Missing {len(missing_ids)} segments: {', '.join(missing_ids[:5])}",
        })

    full_src = "\n".join(joined_src)
    full_my = "\n".join(joined_my)
    anti_summary = evaluate_anti_summary(full_src, full_my) if full_src else None
    if anti_summary and anti_summary["char_ratio"] < 0.62:
        hard_fails.append({
            "rule": "V14.possible_summary",
            "segment": "document",
            "excerpt": f"burmese/source char_ratio={anti_summary['char_ratio']:.2f} (<0.62); possible silent summarization",
        })

    glossary_warnings: list[dict[str, Any]] = []
    if glossary_entries:
        active = slice_active_glossary(glossary_entries, full_src) if full_src else glossary_entries
        for entry in active:
            gtype = entry.get("type", "exact")
            if gtype in ("exact", "phrase_callback", "domain_context") and not _count_burmese_terms(full_my, entry):
                glossary_warnings.append({
                    "rule": f"GLOSSARY.{gtype}_missing",
                    "term": entry["term"],
                    "expected": entry["burmese"],
                })

    return {
        "file": str(tpath),
        "status": "pass" if not hard_fails else "fail",
        "hard_fails": hard_fails,
        "fixes": all_fixes,
        "turn_parity": None,
        "anti_summary": anti_summary,
        "glossary_warnings": glossary_warnings,
        "telemetry": {
            "hmu_count": len(HMU_WORD_RE.findall(full_my)),
            "haa_count": len(HAA_TOPIC_RE.findall(full_my)),
            "copula_bloat_count": len(COPULA_BLOAT_RE.findall(full_my)),
            "thuma_count": len(THUMA_RE.findall(full_my)),
            "thin_count": len(THIN_RE.findall(full_my)),
        },
    }


def check_file(
    target_path: str | Path,
    *,
    source_path: str | Path | None = None,
    glossary_path: str | Path | None = None,
    in_place: bool = False,
) -> dict[str, Any]:
    """Check either a Markdown prose file or a Mode A segment JSON file."""
    tp = Path(target_path)
    gloss = load_glossary(glossary_path)
    if tp.suffix.lower() == ".json":
        return check_segment_json(tp, source_path, glossary_entries=gloss, in_place=in_place)
    text = tp.read_text(encoding="utf-8")
    src_text = Path(source_path).read_text(encoding="utf-8") if (source_path and Path(source_path).is_file()) else ""
    out_text, report = check_burmese_text(text, source_text=src_text, glossary_entries=gloss, auto_fix=in_place)
    if in_place and out_text != text:
        tp.write_text(out_text, encoding="utf-8")
    report["file"] = str(tp)
    return report
