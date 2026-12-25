"""YAML loader/dumper with PyYAML fast-path and strict pure-stdlib fallback.

Supports the structured subset used by `glossary.yaml` and `release_config.yaml`:
- Nested mappings & sequences (including lists of dicts)
- Inline lists `[a, b]` and inline empty `{}` / `[]`
- Single- and double-quoted strings with escapes
- Unquoted Unicode/Burmese strings
- Booleans (`true`/`false`), ints, floats, `null`/`~`
- Blank lines and `#` comments outside quotes
"""

from __future__ import annotations

import json
import re
from typing import Any

try:
    import yaml as _pyyaml  # type: ignore
except ImportError:
    _pyyaml = None


def _strip_comment(line: str) -> str:
    in_sq = False
    in_dq = False
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\" and in_dq and i + 1 < n:
            i += 2
            continue
        if ch == "'" and not in_dq:
            if in_sq and i + 1 < n and line[i + 1] == "'":
                i += 2
                continue
            in_sq = not in_sq
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "#" and not in_sq and not in_dq:
            if i == 0 or line[i - 1].isspace():
                return line[:i].rstrip()
        i += 1
    return line.rstrip()


def _split_inline_items(inner: str) -> list[str]:
    items: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    depth = 0
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and in_dq and i + 1 < len(inner):
            buf.append(ch)
            buf.append(inner[i + 1])
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
        elif not in_sq and not in_dq:
            if ch in "[{":
                depth += 1
                buf.append(ch)
            elif ch in "]}":
                depth -= 1
                buf.append(ch)
            elif ch == "," and depth == 0:
                items.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            else:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _parse_scalar(raw: str) -> Any:
    s = raw.strip()
    if s == "" or s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if s == "[]":
        return []
    if s == "{}":
        return {}
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in _split_inline_items(inner)]
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        if not inner:
            return {}
        out: dict[str, Any] = {}
        for part in _split_inline_items(inner):
            k, v = _split_key_value(part)
            out[k] = _parse_scalar(v)
        return out
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return s[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(s) >= 2 and s[0] == "'" and s[-1] == "'":
        return s[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+", s):
        try:
            return int(s)
        except ValueError:
            return s
    if re.fullmatch(r"-?\d+\.\d+", s):
        try:
            return float(s)
        except ValueError:
            return s
    return s


def _split_key_value(text: str) -> tuple[str, str]:
    in_sq = False
    in_dq = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and in_dq and i + 1 < len(text):
            i += 2
            continue
        if ch == "'" and not in_dq:
            if in_sq and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_sq = not in_sq
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == ":" and not in_sq and not in_dq:
            if i + 1 == len(text) or text[i + 1].isspace():
                raw_key = text[:i].strip()
                val = text[i + 1 :].strip()
                key = str(_parse_scalar(raw_key))
                return key, val
        i += 1
    raise ValueError(f"Expected YAML mapping 'key: value', got: {text!r}")


def _is_mapping_line(text: str) -> bool:
    try:
        _split_key_value(text)
        return True
    except ValueError:
        return False


def _preprocess_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for raw in text.splitlines():
        cleaned = _strip_comment(raw)
        if not cleaned.strip():
            continue
        if cleaned.strip() in ("---", "..."):
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        if "\t" in cleaned[:indent]:
            raise ValueError("Tabs are not allowed in YAML indentation")
        out.append((indent, cleaned.lstrip(" ")))
    return out


def _parse_block(lines: list[tuple[int, str]], idx: int, base_indent: int) -> tuple[Any, int]:
    if idx >= len(lines):
        return None, idx
    indent, content = lines[idx]
    if content.startswith("- ") or content == "-":
        return _parse_list(lines, idx, indent)
    return _parse_dict(lines, idx, indent)


def _parse_list(lines: list[tuple[int, str]], idx: int, base_indent: int) -> tuple[list[Any], int]:
    result: list[Any] = []
    n = len(lines)
    while idx < n:
        indent, content = lines[idx]
        if indent < base_indent:
            break
        if indent != base_indent or not (content == "-" or content.startswith("- ")):
            break
        rest = content[1:].strip() if content.startswith("- ") else ""
        idx += 1
        if not rest:
            if idx < n and lines[idx][0] > base_indent:
                item, idx = _parse_block(lines, idx, lines[idx][0])
            else:
                item = None
            result.append(item)
            continue
        if _is_mapping_line(rest):
            key, val_raw = _split_key_value(rest)
            d: dict[str, Any] = {}
            if val_raw == "":
                if idx < n and lines[idx][0] > base_indent:
                    d[key], idx = _parse_block(lines, idx, lines[idx][0])
                else:
                    d[key] = None
            else:
                d[key] = _parse_scalar(val_raw)
            if idx < n and lines[idx][0] > base_indent:
                item_indent = lines[idx][0]
                extra, idx = _parse_dict(lines, idx, item_indent)
                d.update(extra)
            result.append(d)
        else:
            result.append(_parse_scalar(rest))
    return result, idx


def _parse_dict(lines: list[tuple[int, str]], idx: int, base_indent: int) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    n = len(lines)
    while idx < n:
        indent, content = lines[idx]
        if indent < base_indent:
            break
        if indent > base_indent:
            raise ValueError(f"Unexpected indentation at line: {content!r}")
        if content == "-" or content.startswith("- "):
            break
        key, val_raw = _split_key_value(content)
        idx += 1
        if val_raw == "":
            if idx < n and lines[idx][0] > base_indent:
                result[key], idx = _parse_block(lines, idx, lines[idx][0])
            elif idx < n and lines[idx][0] == base_indent and (lines[idx][1] == "-" or lines[idx][1].startswith("- ")):
                result[key], idx = _parse_list(lines, idx, base_indent)
            else:
                result[key] = None
        else:
            result[key] = _parse_scalar(val_raw)
    return result, idx


def _needs_quotes(s: str) -> bool:
    if s == "" or s != s.strip():
        return True
    lower = s.lower()
    if lower in ("true", "false", "null", "none", "~"):
        return True
    if re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return True
    if s[0] in "-?:,[]{}#&*!|>'\"%@`":
        return True
    if ": " in s or s.endswith(":") or " #" in s or "\n" in s or "\r" in s or "\t" in s:
        return True
    return False


def _format_scalar(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val)
    if _needs_quotes(s):
        return json.dumps(s, ensure_ascii=False)
    return s


def _dump_block(val: Any, indent: int = 0) -> list[str]:
    pad = " " * indent
    if isinstance(val, dict):
        if not val:
            return [f"{pad}{{}}"]
        out: list[str] = []
        for k, v in val.items():
            fk = _format_scalar(str(k))
            if isinstance(v, dict):
                if not v:
                    out.append(f"{pad}{fk}: {{}}")
                else:
                    out.append(f"{pad}{fk}:")
                    out.extend(_dump_block(v, indent + 2))
            elif isinstance(v, list):
                if not v:
                    out.append(f"{pad}{fk}: []")
                elif all(not isinstance(x, (dict, list)) for x in v):
                    inline = ", ".join(_format_scalar(x) for x in v)
                    if len(inline) <= 72:
                        out.append(f"{pad}{fk}: [{inline}]")
                    else:
                        out.append(f"{pad}{fk}:")
                        out.extend(_dump_block(v, indent + 2))
                else:
                    out.append(f"{pad}{fk}:")
                    out.extend(_dump_block(v, indent + 2))
            else:
                out.append(f"{pad}{fk}: {_format_scalar(v)}")
        return out
    if isinstance(val, list):
        if not val:
            return [f"{pad}[]"]
        out = []
        for item in val:
            if isinstance(item, dict) and item:
                first = True
                for k, v in item.items():
                    fk = _format_scalar(str(k))
                    prefix = f"{pad}- " if first else f"{pad}  "
                    first = False
                    if isinstance(v, dict):
                        if not v:
                            out.append(f"{prefix}{fk}: {{}}")
                        else:
                            out.append(f"{prefix}{fk}:")
                            out.extend(_dump_block(v, indent + 4))
                    elif isinstance(v, list):
                        if not v:
                            out.append(f"{prefix}{fk}: []")
                        elif all(not isinstance(x, (dict, list)) for x in v):
                            inline = ", ".join(_format_scalar(x) for x in v)
                            if len(inline) <= 68:
                                out.append(f"{prefix}{fk}: [{inline}]")
                            else:
                                out.append(f"{prefix}{fk}:")
                                out.extend(_dump_block(v, indent + 4))
                        else:
                            out.append(f"{prefix}{fk}:")
                            out.extend(_dump_block(v, indent + 4))
                    else:
                        out.append(f"{prefix}{fk}: {_format_scalar(v)}")
            elif isinstance(item, list) and item:
                out.append(f"{pad}-")
                out.extend(_dump_block(item, indent + 2))
            else:
                out.append(f"{pad}- {_format_scalar(item)}")
        return out
    return [f"{pad}{_format_scalar(val)}"]


def loads_yaml(text: str, *, force_stdlib: bool = False) -> Any:
    """Parse YAML text into Python objects."""
    if not force_stdlib and _pyyaml is not None:
        return _pyyaml.safe_load(text)
    lines = _preprocess_lines(text)
    if not lines:
        return None
    data, idx = _parse_block(lines, 0, lines[0][0])
    if idx != len(lines):
        raise ValueError(f"Unparsed trailing YAML line: {lines[idx][1]!r}")
    return data


def dumps_yaml(data: Any, *, force_stdlib: bool = False) -> str:
    """Serialize Python objects into clean UTF-8 YAML."""
    if not force_stdlib and _pyyaml is not None:
        return _pyyaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    return "\n".join(_dump_block(data, 0)) + "\n"
