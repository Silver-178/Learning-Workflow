"""V0.2.0 tests for multi-platform output quality verification and real file read-back."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    (root / "scripts").mkdir(parents=True)
    for source in sorted((ROOT / "scripts").glob("*.py")):
        shutil.copyfile(source, root / "scripts" / source.name)
    (root / "SKILL.md").write_text("---\nname: learning-workflow\ndescription: fixture\n---\n", encoding="utf-8")
    shutil.copytree(ROOT / "memory" / "templates", root / "memory" / "templates")
    return root


def _make_docx(path: Path, body_xml: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("word/document.xml", doc_xml)
    return path


VALID_OBSIDIAN = """# Thermodynamics Lecture 1

## Core Concepts

> [!important] 重点：第一定律
> 闭口系统能量守恒表示为 $\\Delta U = Q - W$。

$$
dU = \\delta Q - \\delta W
$$

> [!warning] 易错点
> 区分物理学与工程热力学中功的正负号约定。

| 符号 | 含义 | 单位 | 说明 |
|---|---|---|---|
| U | 内能 | J | 状态函数 |
| Q | 热量 | J | 过程量 |

```mermaid
flowchart TD
  A["Closed System"] --> B["Energy Balance"]
  B --> C["State Function U"]
```

相关概念：[[Second Law]]

> [!tip]- 延伸阅读与来源
> 来源：MIT OCW 2.005 (https://ocw.mit.edu/courses/2-005/)
"""


def test_obsidian_valid_and_invalid_cases(workspace):
    from output_quality import check_output

    ok = check_output(workspace, {"platform": "obsidian", "content": VALID_OBSIDIAN})
    assert ok["ok"] is True, ok["errors"]

    # Unclosed math
    bad_math = check_output(workspace, {"platform": "obsidian", "content": "# Title\n\nEnergy $E = mc^2 is unclosed.\n"})
    assert bad_math["ok"] is False
    assert bad_math["checks"]["syntax"] == "FAIL"

    # Skipped heading level (# -> ####)
    bad_head = check_output(workspace, {"platform": "obsidian", "content": "# Title\n\n#### Too Deep\n"})
    assert bad_head["ok"] is False
    assert bad_head["checks"]["structure"] == "FAIL"

    # Wide table (>6 columns)
    wide_tbl = "# Title\n\n| c1 | c2 | c3 | c4 | c5 | c6 | c7 |\n|---|---|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 | 6 | 7 |\n"
    res_wide = check_output(workspace, {"platform": "obsidian", "content": wide_tbl})
    assert res_wide["ok"] is False
    assert res_wide["checks"]["tables"] == "FAIL"

    # Overlong cell (>120 chars)
    long_cell = "# Title\n\n| A | B |\n|---|---|\n| ok | " + ("x" * 130) + " |\n"
    res_cell = check_output(workspace, {"platform": "obsidian", "content": long_cell})
    assert res_cell["ok"] is False
    assert res_cell["checks"]["tables"] == "FAIL"

    # Unenabled plugin block
    plugin_doc = "# Title\n\n```dataview\nTABLE file.name FROM #course\n```\n"
    assert check_output(workspace, {"platform": "obsidian", "content": plugin_doc})["ok"] is False
    assert check_output(workspace, {"platform": "obsidian", "content": plugin_doc, "allowed_plugins": ["dataview"]})["ok"] is True

    # Fake interactive text
    fake_ui = "# Title\n\n[点击展开] 查看解析\n"
    assert check_output(workspace, {"platform": "obsidian", "content": fake_ui})["ok"] is False

    # Mixed/invalid Mermaid syntax (pie with arrow) and HTML inside Mermaid
    bad_mermaid = "# Title\n\n```mermaid\npie\n  A --> B\n```\n"
    assert check_output(workspace, {"platform": "obsidian", "content": bad_mermaid})["ok"] is False

    html_mermaid = '# Title\n\n```mermaid\nflowchart TD\n  A["<b>Bold</b>"] --> B["Next"]\n```\n'
    assert check_output(workspace, {"platform": "obsidian", "content": html_mermaid})["ok"] is False

    # Incompatible raw HTML
    bad_html = '# Title\n\n<span style="color:red">Important</span>\n'
    assert check_output(workspace, {"platform": "obsidian", "content": bad_html})["ok"] is False


def test_markdown_word_and_plain_text_compatibility(workspace):
    from output_quality import check_output

    clean_md = "# Chapter 1\n\n## Summary\n\nStandard Markdown paragraph with $a^2 + b^2 = c^2$.\n\n| Term | Meaning |\n|---|---|\n| ATP | Energy carrier |\n"
    assert check_output(workspace, {"platform": "markdown", "content": clean_md})["ok"] is True

    # Markdown rejects Obsidian callouts & wikilinks
    assert check_output(workspace, {"platform": "markdown", "content": "# T\n\n> [!note] Note\n> text\n"})["ok"] is False
    assert check_output(workspace, {"platform": "markdown", "content": "# T\n\nSee [[Concept]].\n"})["ok"] is False

    # Word rejects raw Mermaid & Obsidian syntax
    assert check_output(workspace, {"platform": "word", "content": VALID_OBSIDIAN})["ok"] is False
    assert check_output(workspace, {"platform": "word", "content": clean_md})["ok"] is True

    # Plain text rejects Markdown tables, headings, callouts, HTML
    clean_txt = "Chapter 1: Summary\n\n1. ATP transfers chemical energy in cells.\nSource: Campbell Biology p. 142\n"
    assert check_output(workspace, {"platform": "plain_text", "content": clean_txt})["ok"] is True
    assert check_output(workspace, {"platform": "plain_text", "content": clean_md})["ok"] is False


def test_real_file_readback_encoding_and_docx_checks(workspace, tmp_path):
    from output_quality import check_output

    out_dir = workspace / "data" / "professional" / "thermo" / "outputs"
    out_dir.mkdir(parents=True)

    # Bad UTF-8 file fails encoding check
    bad_file = out_dir / "bad_utf8.md"
    bad_file.write_bytes(b"# Title\n\n\xff\xfe broken bytes\n")
    res_bad = check_output(workspace, {"platform": "markdown", "file": "data/professional/thermo/outputs/bad_utf8.md"})
    assert res_bad["ok"] is False
    assert res_bad["checks"]["encoding"] == "FAIL"

    # Good UTF-8 Obsidian file passes
    good_file = out_dir / "lecture1.md"
    good_file.write_text(VALID_OBSIDIAN, encoding="utf-8")
    res_good = check_output(workspace, {"platform": "obsidian", "file": "data/professional/thermo/outputs/lecture1.md"})
    assert res_good["ok"] is True

    # Valid .docx read-back
    docx_ok = _make_docx(
        out_dir / "handout.docx",
        "<w:p><w:r><w:t>Chapter 1 Thermodynamics</w:t></w:r></w:p>"
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Term</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>Definition</w:t></w:r></w:p></w:tc></w:tr></w:tbl>",
    )
    res_docx = check_output(workspace, {"platform": "word", "file": docx_ok.relative_to(workspace).as_posix()})
    assert res_docx["ok"] is True, res_docx["errors"]

    # .docx with leaked Obsidian callout fails
    docx_leak = _make_docx(
        out_dir / "leak.docx",
        "<w:p><w:r><w:t>&gt; [!important] Leaked Obsidian syntax</w:t></w:r></w:p>",
    )
    res_leak = check_output(workspace, {"platform": "word", "file": docx_leak.relative_to(workspace).as_posix()})
    assert res_leak["ok"] is False

    # .docx with wide 8-col table fails
    cells = "".join("<w:tc><w:p><w:r><w:t>c</w:t></w:r></w:p></w:tc>" for _ in range(8))
    docx_wide = _make_docx(out_dir / "wide.docx", f"<w:tbl><w:tr>{cells}</w:tr></w:tbl>")
    assert check_output(workspace, {"platform": "word", "file": docx_wide.relative_to(workspace).as_posix()})["ok"] is False

    # Path escape outside project fails closed
    outside = tmp_path / "outside.md"
    outside.write_text("# Escape\n", encoding="utf-8")
    with pytest.raises(ValueError):
        check_output(workspace, {"platform": "markdown", "file": "../outside.md"})


def test_alignment_sources_and_duplicate_content_checks(workspace):
    from course_plan import save_plan
    from output_quality import check_output

    save_plan(workspace, "professional", "thermo", {
        "material_mode": "no_materials",
        "output_target": "obsidian",
        "goals": {"objective": "Learn thermo", "exam_scope": "First law only"},
        "materials": [],
        "external_sources": [{
            "id": "mit", "title": "MIT OCW", "source_type": "university-course",
            "url": "https://ocw.mit.edu/courses/2-005/", "cross_checked": True,
            "verification": "cross-checked", "summary": "First law notes",
        }],
        "knowledge_map": [{
            "unit": "U1", "title": "First Law", "order": 1, "prerequisites": [],
            "concepts": ["first_law"], "priority": "core", "in_exam_scope": True, "source_refs": ["mit"],
        }],
        "conflicts": [{
            "id": "c1", "kind": "source_dispute", "sources": ["mit"],
            "description": "Sign convention difference", "status": "open",
        }],
    })

    # Missing source attribution in no_materials mode -> fails alignment check
    no_src = "# First Law\n\nEnergy is conserved in all closed systems.\n"
    res_no_src = check_output(workspace, {"content": no_src, "concepts": ["first_law"]}, kind="professional", course="thermo")
    assert res_no_src["ok"] is False
    assert res_no_src["checks"]["alignment"] == "FAIL"

    # Duplicate paragraph (>60 chars) fails content_integrity
    para = "Thermodynamics deals with heat, work, temperature, and energy transfer across boundaries."
    dup_doc = f"# First Law\n\n{para}\n\n{para}\n\n来源：https://ocw.mit.edu/courses/2-005/\n"
    res_dup = check_output(workspace, {"content": dup_doc, "concepts": ["first_law"]}, kind="professional", course="thermo")
    assert res_dup["ok"] is False
    assert res_dup["checks"]["content_integrity"] == "FAIL"


def test_check_output_cli_via_study(workspace):
    out_dir = workspace / "data" / "professional" / "thermo" / "outputs"
    out_dir.mkdir(parents=True)
    (out_dir / "ch1.md").write_text(VALID_OBSIDIAN, encoding="utf-8")

    ok = subprocess.run(
        [sys.executable, "-B", str(workspace / "scripts" / "study.py"),
         "professional", "thermo", "check-output", "--input", "-"],
        input=json.dumps({"platform": "obsidian", "file": "data/professional/thermo/outputs/ch1.md"}),
        capture_output=True, text=True, encoding="utf-8", cwd=workspace, timeout=20,
    )
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["ok"] is True

    bad = subprocess.run(
        [sys.executable, "-B", str(workspace / "scripts" / "study.py"),
         "professional", "thermo", "check-output", "--input", "-"],
        input=json.dumps({"platform": "word", "file": "data/professional/thermo/outputs/ch1.md"}),
        capture_output=True, text=True, encoding="utf-8", cwd=workspace, timeout=20,
    )
    assert bad.returncode == 2
    assert json.loads(bad.stdout)["ok"] is False
