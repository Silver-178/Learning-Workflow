"""P5 F03 — the shipped hygiene check must exist, be generic, and fail loudly."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def tree(tmp_path, extra=None, files=None):
    root = tmp_path / "tree"
    base = {
        "SKILL.md": "---\nname: learning-workflow\ndescription: fixture\n---\n",
        "scripts/safe_paths.py": "# guard\n",
        "README.md": "# readme\n",
    }
    for name, body in {**base, **(files or {})}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    for name in extra or []:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    return root


def test_a_clean_tree_passes(tmp_path):
    from hygiene_check import scan

    report = scan(tree(tmp_path))
    assert report["verdict"] == "PASS", report["findings"]
    assert report["files_scanned"] >= 2


def test_an_absolute_path_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path, files={"docs/note.md": "see D" + ":/somewhere/file.txt\n"})
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "absolute_windows_path" for item in report["findings"])


def test_a_home_path_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path, files={"docs/note.md": "stored under /Users/" + "someone/data\n"})
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "posix_home_path" for item in report["findings"])


def test_an_email_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path, files={"docs/contact.md": "write to teacher" + "@" + "example.org\n"})
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "email_address" for item in report["findings"])


def test_a_credential_shape_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path, files={"docs/keys.md": "token sk-" + "a" * 24 + "\n"})
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "api_key_shape" for item in report["findings"])


def test_runtime_data_is_skipped_not_flagged(tmp_path):
    """A used installation legitimately owns data/; shipping rules live in verify_release."""
    from hygiene_check import scan

    root = tree(tmp_path, extra=["data/programming/demo/study.sqlite3"])
    report = scan(root)
    assert report["verdict"] == "PASS", report["findings"]


def test_a_database_outside_the_runtime_dirs_still_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path, extra=["docs/export/dump.sqlite3"])
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "forbidden_file" for item in report["findings"])


def test_a_link_fails(tmp_path):
    from hygiene_check import scan

    root = tree(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "linked"
    made = False
    if sys.platform == "win32":
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                                capture_output=True)
        made = result.returncode == 0 and link.exists()
    if not made:
        try:
            link.symlink_to(outside, target_is_directory=True)
            made = True
        except (OSError, NotImplementedError):
            made = False
    if not made:
        pytest.skip("link creation is not permitted on this host")
    report = scan(root)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "link" for item in report["findings"])


def test_the_cli_exits_non_zero_on_findings(tmp_path):
    root = tree(tmp_path, files={"docs/note.md": "see D" + ":/somewhere\n"})
    done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "hygiene_check.py"), str(root)],
                          capture_output=True, text=True)
    assert done.returncode == 1, done.stdout
    assert "verdict=FAIL" in done.stdout


def test_the_cli_exits_zero_on_a_clean_tree(tmp_path):
    root = tree(tmp_path)
    done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "hygiene_check.py"), str(root), "--json"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
    assert json.loads(done.stdout)["verdict"] == "PASS"


def test_the_shipped_check_carries_no_private_marker():
    text = (ROOT / "scripts" / "hygiene_check.py").read_text(encoding="utf-8").lower()
    for private in ("computational", "ielts", "r07", "quarantine/computational"):
        assert private not in text, f"hygiene_check.py leaks {private}"


def test_the_repository_itself_is_clean():
    done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "hygiene_check.py"), str(ROOT)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
