"""Multi-platform output quality gate with real file and DOCX read-back verification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from course_plan import align as align_course, load_plan
from safe_paths import bounded, project_root

PLATFORMS = ("obsidian", "word", "markdown", "plain_text")
PLUGIN_LANGS = {
    "dataview", "dataviewjs", "tasks", "echarts", "plotly", "vega", "vega-lite",
    "chart", "kanban", "tracker", "excalidraw", "buttons", "meta-bind",
    "leaflet", "timeline-plugin",
}
MERMAID_HEADERS = (
    "flowchart", "graph", "sequenceDiagram", "classDiagram", "stateDiagram",
    "stateDiagram-v2", "erDiagram", "gantt", "pie", "mindmap", "timeline",
    "quadrantChart", "xychart-beta", "gitGraph", "journey", "C4Context",
    "sankey-beta", "block-beta",
)
_FLOW_ARROW_RE = re.compile(r"-->|-.->|==>|<-->|---")
_MOJIBAKE_RE = re.compile(r"(?:Ã©|â€”|â€“|â€œ|ï¼|Ã¥|Ã¤|Ã¶|Â\xa0)")
_INCOMPATIBLE_HTML_RE = re.compile(
    r"<\s*(?:script|iframe|style|font|button|input|form)\b|style\s*=\s*[\"'][^\"']*color\s*:",
    re.IGNORECASE,
)
_ANY_HTML_TAG_RE = re.compile(r"<\s*/?(?:[A-Za-z][A-Za-z0-9]*)\b[^>]*>")
_FAKE_INTERACTIVE_RE = re.compile(
    r"\[(?:点击展开|点击查看|展开解析|展开|折叠|Click to expand|Click here|Button:[^\]]+)\]",
    re.IGNORECASE,
)
_CALLOUT_RE = re.compile(r"^\s*>\s*\[![A-Za-z0-9_-]+\]")
_DEEP_CALLOUT_RE = re.compile(r"^\s*(?:>\s*){3,}\[![A-Za-z0-9_-]+\]")
_WIKILINK_RE = re.compile(r"!?\[\[[^\]\n]+\]\]")
_HIGHLIGHT_RE = re.compile(r"==[^=\n]+==")
_SOURCE_MARKER_RE = re.compile(
    r"https?://|\bDOI\b|\bISBN\b|来源|出处|参考文献|参考资料|Source:|Reference:",
    re.IGNORECASE,
)
_CONFLICT_ACK_RE = re.compile(
    r"冲突|分歧|争议|差异|约定不同|conflict|discrepancy|disputed|convention",
    re.IGNORECASE,
)
_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
_HEADING_RE = re.compile(r"^(#{1,6})(?:\s+(.*))?$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")
_DOCX_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _split_fences(lines: list[str]) -> tuple[list[tuple[int, str]], list[dict], list[str]]:
    """Split lines into non-fenced lines, fenced blocks, and fence balance errors."""
    outside: list[tuple[int, str]] = []
    fences: list[dict] = []
    errors: list[str] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_start = 0
    fence_body: list[str] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not in_fence:
            m = re.match(r"^(`{3,}|~{3,})(.*)$", stripped)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                fence_lang = m.group(2).strip().split()[0].lower() if m.group(2).strip() else ""
                fence_start = idx
                fence_body = []
                continue
            outside.append((idx, line))
        else:
            close_re = re.compile(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$")
            if close_re.match(stripped):
                fences.append({
                    "start": fence_start,
                    "end": idx,
                    "lang": fence_lang,
                    "body": fence_body,
                })
                in_fence = False
            else:
                fence_body.append(line)

    if in_fence:
        errors.append(f"line {fence_start}: unclosed fenced code block")
    return outside, fences, errors


def _check_encoding(text: str) -> list[str]:
    errors: list[str] = []
    if "\ufffd" in text:
        errors.append("encoding: replacement character U+FFFD detected")
    if "\x00" in text:
        errors.append("encoding: NUL byte detected")
    for idx, ch in enumerate(text):
        code = ord(ch)
        if code < 32 and ch not in ("\n", "\r", "\t"):
            errors.append(f"encoding: disallowed control character at offset {idx}")
            break
    if _MOJIBAKE_RE.search(text):
        errors.append("encoding: suspected mojibake sequence detected")
    return errors


def _check_structure(outside: list[tuple[int, str]], fence_errors: list[str], plain_text_raw: str) -> tuple[list[str], int]:
    errors = list(fence_errors)
    if not plain_text_raw.strip():
        errors.append("structure: output content is empty")
        return errors, 0
    prev_level = 0
    heading_count = 0
    for lineno, line in outside:
        m = _HEADING_RE.match(line)
        if not m:
            continue
        level = len(m.group(1))
        title = (m.group(2) or "").strip()
        if not title:
            errors.append(f"line {lineno}: empty Markdown heading")
            continue
        heading_count += 1
        if prev_level and level > prev_level + 1:
            errors.append(f"line {lineno}: skipped heading level from H{prev_level} to H{level}")
        prev_level = level
    return errors, heading_count


def _parse_pipe_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [cell.strip() for cell in s.split("|")]


def _check_tables(outside: list[tuple[int, str]], max_cols: int, max_cell_chars: int) -> tuple[list[str], int]:
    errors: list[str] = []
    table_count = 0
    i = 0
    while i < len(outside):
        lineno, line = outside[i]
        if "<table" in line.lower():
            errors.append(f"line {lineno}: nested or raw HTML <table> is disallowed")
        if "|" in line and i + 1 < len(outside) and _TABLE_SEP_RE.match(outside[i + 1][1]):
            table_count += 1
            header_cells = _parse_pipe_row(line)
            sep_cells = _parse_pipe_row(outside[i + 1][1])
            ncols = len(header_cells)
            if ncols > max_cols:
                errors.append(f"line {lineno}: table has {ncols} columns (max {max_cols})")
            if len(sep_cells) != ncols:
                errors.append(f"line {lineno}: table separator column count ({len(sep_cells)}) != header ({ncols})")
            for cell in header_cells:
                if len(cell) > max_cell_chars:
                    errors.append(f"line {lineno}: table header cell exceeds {max_cell_chars} chars")
            j = i + 2
            while j < len(outside) and "|" in outside[j][1] and not outside[j][1].lstrip().startswith(">"):
                rlineno, rline = outside[j]
                row_cells = _parse_pipe_row(rline)
                if len(row_cells) != ncols:
                    errors.append(f"line {rlineno}: table row has {len(row_cells)} columns, expected {ncols}")
                for cell in row_cells:
                    if len(cell) > max_cell_chars:
                        errors.append(f"line {rlineno}: table cell exceeds {max_cell_chars} chars")
                j += 1
            i = j
            continue
        i += 1
    return errors, table_count


def _check_mermaid(fence: dict) -> list[str]:
    errors: list[str] = []
    start = fence["start"]
    body = [ln for ln in fence["body"] if ln.strip() and not ln.strip().startswith("%%")]
    if not body:
        return [f"line {start}: empty mermaid diagram"]

    header_line = body[0].strip()
    header_word = header_line.split()[0]
    if header_word not in MERMAID_HEADERS:
        errors.append(f"line {start}: unsupported or invalid mermaid diagram type {header_word!r}")
        return errors

    subgraphs = 0
    node_lines = 0
    for offset, ln in enumerate(body, start=1):
        s = ln.strip()
        if re.search(r"<\s*/?(?:b|i|u|br|div|span|font|p|strong|em|script)\b", s, re.IGNORECASE):
            errors.append(f"line {start + offset}: avoid HTML tags inside mermaid labels")
        if s.count('"') % 2 != 0:
            errors.append(f"line {start + offset}: unbalanced quotes in mermaid line")
        if header_word in {"pie", "xychart-beta", "gantt", "gitGraph"} and _FLOW_ARROW_RE.search(s):
            errors.append(f"line {start + offset}: flowchart edges cannot be used inside {header_word}")
        if s.startswith("subgraph "):
            subgraphs += 1
        elif s == "end":
            subgraphs -= 1
            if subgraphs < 0:
                errors.append(f"line {start + offset}: unmatched mermaid 'end'")
        if offset > 1 and not s.startswith(("subgraph ", "end", "classDef ", "style ", "linkStyle ")):
            node_lines += 1

    if subgraphs > 0:
        errors.append(f"line {start}: unclosed mermaid subgraph")
    if node_lines > 25:
        errors.append(f"line {start}: mermaid diagram exceeds 25 node/edge lines (information overload)")
    return errors


def _strip_inline_code(line: str) -> str:
    return re.sub(r"`[^`]*`", "", line)


def _check_syntax(outside: list[tuple[int, str]], fences: list[dict]) -> list[str]:
    errors: list[str] = []
    # Check display math $$ parity across outside lines
    outside_text = "\n".join(_strip_inline_code(ln) for _, ln in outside)
    if outside_text.count("$$") % 2 != 0:
        errors.append("syntax: unclosed $$ display math block")

    in_display = False
    for lineno, raw_line in outside:
        line = _strip_inline_code(raw_line)
        # Track $$ toggles
        parts = line.split("$$")
        if len(parts) > 1:
            # Handle lines that open/close $$
            for idx, part in enumerate(parts):
                if idx > 0:
                    in_display = not in_display
            if len(parts) % 2 == 0:
                continue
        if in_display:
            continue
        cleaned = line.replace(r"\$", "")
        cleaned = re.sub(r"\$\$[^$]*\$\$", "", cleaned)
        dollar_positions = [m.start() for m in re.finditer(r"\$", cleaned)]
        if len(dollar_positions) % 2 != 0:
            if len(dollar_positions) == 1 and re.match(r"^\$\d+(?:[.,]\d+)?(?:\s|$|[,.;:!?)\]])", cleaned[dollar_positions[0]:]):
                pass
            else:
                errors.append(f"line {lineno}: unclosed inline $ math delimiter")

        if re.search(r"\[[^\]]*\]\(\s*\)", line):
            errors.append(f"line {lineno}: Markdown link has empty target")
        if line.count("[[") != line.count("]]"):
            errors.append(f"line {lineno}: unbalanced wikilink brackets")

    for fence in fences:
        if fence["lang"] == "mermaid":
            errors.extend(_check_mermaid(fence))
    return errors


def _check_platform_compat(
    platform: str,
    outside: list[tuple[int, str]],
    fences: list[dict],
    allowed_plugins: set[str],
    *,
    is_docx: bool = False,
) -> list[str]:
    errors: list[str] = []
    for lineno, line in outside:
        if _INCOMPATIBLE_HTML_RE.search(line):
            errors.append(f"line {lineno}: incompatible raw HTML or inline color styling")
        if _FAKE_INTERACTIVE_RE.search(line):
            errors.append(f"line {lineno}: pseudo-interactive placeholder text is disallowed")

        if platform == "obsidian":
            if _DEEP_CALLOUT_RE.match(line):
                errors.append(f"line {lineno}: callout nesting exceeds 2 levels")
            hm = _HEADING_RE.match(line)
            if hm and len(_EMOJI_RE.findall(hm.group(2) or "")) > 3:
                errors.append(f"line {lineno}: excessive decorative icons in heading")
        elif platform in {"word", "markdown"}:
            if _CALLOUT_RE.match(line):
                errors.append(f"line {lineno}: Obsidian callout syntax is not compatible with {platform}")
            if _WIKILINK_RE.search(line):
                errors.append(f"line {lineno}: Obsidian wikilink/embed is not compatible with {platform}")
            if _HIGHLIGHT_RE.search(line):
                errors.append(f"line {lineno}: Obsidian ==highlight== is not compatible with {platform}")
            if platform == "word" and re.search(r"<\s*/?details\b", line, re.IGNORECASE):
                errors.append(f"line {lineno}: <details> collapsible HTML is not compatible with word")
        elif platform == "plain_text":
            if _HEADING_RE.match(line):
                errors.append(f"line {lineno}: Markdown # heading syntax is disallowed in plain_text")
            if _TABLE_SEP_RE.match(line):
                errors.append(f"line {lineno}: Markdown table syntax is disallowed in plain_text")
            if _CALLOUT_RE.match(line):
                errors.append(f"line {lineno}: callout syntax is disallowed in plain_text")
            if _WIKILINK_RE.search(line):
                errors.append(f"line {lineno}: wikilink syntax is disallowed in plain_text")
            if _ANY_HTML_TAG_RE.search(line):
                errors.append(f"line {lineno}: HTML tags are disallowed in plain_text")
            if re.search(r"!\[[^\]]*\]\([^)]+\)", line):
                errors.append(f"line {lineno}: Markdown image syntax is disallowed in plain_text")

    for fence in fences:
        lang = fence["lang"]
        start = fence["start"]
        is_plugin = lang in PLUGIN_LANGS or lang.startswith("ad-")
        if platform == "obsidian":
            if is_plugin and lang not in allowed_plugins:
                errors.append(f"line {start}: plugin block {lang!r} is not enabled in allowed_plugins")
        elif platform == "word":
            if lang == "mermaid":
                errors.append(f"line {start}: raw mermaid fence is not rendered natively in word; provide image or static fallback")
            if is_plugin:
                errors.append(f"line {start}: plugin block {lang!r} is incompatible with word")
        elif platform == "markdown":
            if is_plugin:
                errors.append(f"line {start}: plugin block {lang!r} is incompatible with standard markdown")
        elif platform == "plain_text":
            errors.append(f"line {start}: fenced block is disallowed in plain_text")
    return errors


def _check_alignment_and_integrity(
    root: Path,
    text: str,
    outside: list[tuple[int, str]],
    spec: dict,
    kind: str | None,
    course: str | None,
) -> tuple[list[str], list[str], list[str], list[str]]:
    align_errors: list[str] = []
    align_warnings: list[str] = []
    integrity_errors: list[str] = []
    integrity_warnings: list[str] = []

    plan = load_plan(root, kind, course) if (kind and course) else None
    declared_concepts = spec.get("concepts") or []
    require_sources = spec.get("require_sources")

    if plan:
        mapped = {
            cid: unit
            for unit in plan["knowledge_map"]
            for cid in unit["concepts"]
        }
        for cid in declared_concepts:
            if cid not in mapped:
                align_errors.append(f"alignment: concept {cid!r} is not in course knowledge_map")
            elif not mapped[cid]["in_exam_scope"]:
                align_warnings.append(f"alignment: concept {cid!r} is outside exam_scope in course_plan")
        if require_sources is None and plan["material_mode"] in {"no_materials", "partial_materials"}:
            require_sources = True
        open_conflicts = [c for c in plan["conflicts"] if c["status"] == "open"]
        if open_conflicts and not _CONFLICT_ACK_RE.search(text):
            align_warnings.append("alignment: open course conflicts exist and are not acknowledged in output")
        disputed = [
            c for c in plan["knowledge_claims"]
            if c["epistemic_status"] == "disputed" and (not declared_concepts or c["concept"] in declared_concepts)
        ]
        if disputed and not _CONFLICT_ACK_RE.search(text):
            integrity_warnings.append("content_integrity: disputed claim applies to covered concepts without explicit caveat")

    if require_sources and not _SOURCE_MARKER_RE.search(text):
        align_errors.append("alignment: source attribution/URL/citation is required for external or partial materials")

    # Duplicate H1 or duplicate substantive paragraphs (>= 60 chars)
    seen_h1: set[str] = set()
    for lineno, line in outside:
        if line.startswith("# ") and not line.startswith("##"):
            h = " ".join(line[2:].casefold().split())
            if h in seen_h1:
                integrity_errors.append(f"line {lineno}: duplicate top-level heading {line[2:].strip()!r}")
            seen_h1.add(h)

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", "\n".join(ln for _, ln in outside)) if p.strip()]
    seen_paras: set[str] = set()
    for para in paragraphs:
        if para.startswith("#") or para.startswith("|") or para.startswith("> [!"):
            continue
        norm_p = " ".join(para.casefold().split())
        if len(norm_p) >= 60:
            if norm_p in seen_paras:
                integrity_errors.append("content_integrity: duplicate substantive paragraph detected")
                break
            seen_paras.add(norm_p)

    return align_errors, align_warnings, integrity_errors, integrity_warnings


def _check_docx(
    root: Path,
    path: Path,
    spec: dict,
    kind: str | None,
    course: str | None,
    max_cols: int,
    max_cell_chars: int,
) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    checks = {
        "encoding": "PASS",
        "structure": "PASS",
        "tables": "PASS",
        "syntax": "PASS",
        "platform_compat": "PASS",
        "alignment": "PASS",
        "content_integrity": "PASS",
    }

    try:
        with zipfile.ZipFile(path) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("missing word/document.xml")
            xml_bytes = zf.read("word/document.xml")
        xml_text = xml_bytes.decode("utf-8")
        doc_root = ET.fromstring(xml_text)
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, ET.ParseError, ValueError) as exc:
        checks["encoding"] = "FAIL"
        return {
            "ok": False,
            "platform": "word",
            "source_mode": "file",
            "file": path.relative_to(root).as_posix(),
            "checks": checks,
            "errors": [f"docx read-back failed: {exc}"],
            "warnings": [],
            "stats": {"paragraphs": 0, "tables": 0},
        }

    paragraphs: list[str] = []
    for p_el in doc_root.iter(f"{_DOCX_W_NS}p"):
        parts = [t.text for t in p_el.iter(f"{_DOCX_W_NS}t") if t.text]
        joined = "".join(parts).strip()
        if joined:
            paragraphs.append(joined)

    full_text = "\n\n".join(paragraphs)
    enc_err = _check_encoding(full_text)
    if enc_err:
        checks["encoding"] = "FAIL"
        errors.extend(enc_err)

    if not paragraphs:
        checks["structure"] = "FAIL"
        errors.append("structure: docx contains no readable text paragraphs")

    table_count = 0
    for tbl in doc_root.iter(f"{_DOCX_W_NS}tbl"):
        table_count += 1
        row_widths: list[int] = []
        for tr in tbl.findall(f"{_DOCX_W_NS}tr"):
            cells = tr.findall(f"{_DOCX_W_NS}tc")
            row_widths.append(len(cells))
            if len(cells) > max_cols:
                checks["tables"] = "FAIL"
                errors.append(f"tables: docx table has {len(cells)} columns (max {max_cols})")
            for tc in cells:
                cell_text = "".join(t.text for t in tc.iter(f"{_DOCX_W_NS}t") if t.text).strip()
                if len(cell_text) > max_cell_chars:
                    checks["tables"] = "FAIL"
                    errors.append(f"tables: docx table cell exceeds {max_cell_chars} chars")
        if len(set(row_widths)) > 1:
            checks["tables"] = "FAIL"
            errors.append("tables: docx table rows have inconsistent column counts")

    outside = [(i + 1, line) for i, line in enumerate(full_text.splitlines())]
    _, fences, fence_err = _split_fences(full_text.splitlines())
    if fence_err:
        checks["structure"] = "FAIL"
        errors.extend(fence_err)

    compat_err = _check_platform_compat("word", outside, fences, set(), is_docx=True)
    if compat_err:
        checks["platform_compat"] = "FAIL"
        errors.extend(compat_err)

    if spec.get("check_alignment", True):
        ae, aw, ie, iw = _check_alignment_and_integrity(root, full_text, outside, spec, kind, course)
        if ae:
            checks["alignment"] = "FAIL"
            errors.extend(ae)
        if ie:
            checks["content_integrity"] = "FAIL"
            errors.extend(ie)
        warnings.extend(aw)
        warnings.extend(iw)

    return {
        "ok": len(errors) == 0,
        "platform": "word",
        "source_mode": "file",
        "file": path.relative_to(root).as_posix(),
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "stats": {"paragraphs": len(paragraphs), "tables": table_count},
    }


def check_output(root: Path, spec: dict, *, kind: str | None = None, course: str | None = None) -> dict:
    """Validate generated content or an actual output file against platform & quality standards."""
    if not isinstance(spec, dict):
        raise ValueError("output check spec must be a JSON object")
    allowed_keys = {
        "platform", "file", "content", "allowed_plugins", "concepts",
        "require_sources", "max_table_cols", "max_cell_chars", "check_alignment",
    }
    unknown = set(spec) - allowed_keys
    if unknown:
        raise ValueError(f"unexpected spec fields: {', '.join(sorted(unknown))}")

    has_file = "file" in spec and spec["file"] is not None
    has_content = "content" in spec and spec["content"] is not None
    if has_file == has_content:
        raise ValueError("specify exactly one of 'file' or 'content'")

    root = Path(root).resolve(strict=True)
    platform = spec.get("platform")
    if platform is None:
        if kind and course:
            aligned = align_course(root, kind, course)
            platform = aligned["effective"]["output_target"]
        else:
            platform = "markdown"
    if platform not in PLATFORMS:
        raise ValueError(f"unsupported platform: {platform}")

    max_cols = spec.get("max_table_cols", 6)
    max_cell_chars = spec.get("max_cell_chars", 120)
    if type(max_cols) is not int or max_cols < 1:
        raise ValueError("max_table_cols must be a positive integer")
    if type(max_cell_chars) is not int or max_cell_chars < 10:
        raise ValueError("max_cell_chars must be an integer >= 10")

    allowed_plugins = spec.get("allowed_plugins") or []
    if not isinstance(allowed_plugins, list) or any(not isinstance(p, str) for p in allowed_plugins):
        raise ValueError("allowed_plugins must be a list of strings")
    plugin_set = {p.strip().lower() for p in allowed_plugins if p.strip()}

    rel_file: str | None = None
    if has_file:
        if not isinstance(spec["file"], str) or not spec["file"].strip():
            raise ValueError("invalid file path")
        target = bounded(root, root / spec["file"].strip(), must_exist=True)
        if not target.is_file():
            raise ValueError("target path is not a file")
        rel_file = target.relative_to(root).as_posix()
        if target.suffix.lower() == ".docx":
            return _check_docx(root, target, spec, kind, course, max_cols, max_cell_chars)
        raw_bytes = target.read_bytes()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            return {
                "ok": False,
                "platform": platform,
                "source_mode": "file",
                "file": rel_file,
                "checks": {
                    "encoding": "FAIL", "structure": "FAIL", "tables": "PASS",
                    "syntax": "PASS", "platform_compat": "PASS",
                    "alignment": "PASS", "content_integrity": "PASS",
                },
                "errors": [f"encoding: invalid UTF-8 file ({exc})"],
                "warnings": [],
                "stats": {"lines": 0, "headings": 0, "tables": 0, "mermaid_blocks": 0},
            }
    else:
        if not isinstance(spec["content"], str):
            raise ValueError("content must be a string")
        text = spec["content"]

    lines = text.splitlines()
    outside, fences, fence_errors = _split_fences(lines)

    enc_err = _check_encoding(text)
    str_err, heading_count = _check_structure(outside, fence_errors, text)
    tbl_err, table_count = _check_tables(outside, max_cols, max_cell_chars)
    syn_err = _check_syntax(outside, fences)
    compat_err = _check_platform_compat(platform, outside, fences, plugin_set)

    align_err: list[str] = []
    align_warn: list[str] = []
    integ_err: list[str] = []
    integ_warn: list[str] = []
    if spec.get("check_alignment", True):
        align_err, align_warn, integ_err, integ_warn = _check_alignment_and_integrity(
            root, text, outside, spec, kind, course
        )

    checks = {
        "encoding": "PASS" if not enc_err else "FAIL",
        "structure": "PASS" if not str_err else "FAIL",
        "tables": "PASS" if not tbl_err else "FAIL",
        "syntax": "PASS" if not syn_err else "FAIL",
        "platform_compat": "PASS" if not compat_err else "FAIL",
        "alignment": "PASS" if not align_err else "FAIL",
        "content_integrity": "PASS" if not integ_err else "FAIL",
    }
    errors = enc_err + str_err + tbl_err + syn_err + compat_err + align_err + integ_err
    warnings = align_warn + integ_warn
    return {
        "ok": len(errors) == 0,
        "platform": platform,
        "source_mode": "file" if has_file else "content",
        "file": rel_file,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "lines": len(lines),
            "headings": heading_count,
            "tables": table_count,
            "mermaid_blocks": sum(1 for f in fences if f["lang"] == "mermaid"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate generated learning output against platform standards.")
    parser.add_argument("--platform", choices=PLATFORMS, default=None)
    parser.add_argument("--file", default=None, help="Project-relative output file to read back and verify")
    parser.add_argument("--input", default=None, help="JSON spec file within project, or '-' for stdin")
    parser.add_argument("--allowed-plugin", action="append", default=[])
    parser.add_argument("--kind", choices=("professional", "programming"), default=None)
    parser.add_argument("--course", default=None)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()

    try:
        root = project_root(Path(args.root).absolute())
        if args.input:
            raw = sys.stdin.read() if args.input == "-" else bounded(root, root / args.input).read_text(encoding="utf-8-sig")
            spec = json.loads(raw)
        elif args.file:
            spec = {"file": args.file}
            if args.platform:
                spec["platform"] = args.platform
            if args.allowed_plugin:
                spec["allowed_plugins"] = args.allowed_plugin
        else:
            raise ValueError("provide --file or --input")
        result = check_output(root, spec, kind=args.kind, course=args.course)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 2
    except (ValueError, OSError, UnicodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
