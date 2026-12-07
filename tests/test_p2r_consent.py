"""P2-R user confirmation — the boundary must mean the same thing everywhere."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

DOCS = ("SKILL.md", "README.md", "VERIFICATION.md")


def test_every_surface_mentions_confirmation():
    for name in DOCS:
        text = (ROOT / name).read_text(encoding="utf-8-sig").lower()
        assert "consent" in text or "confirm" in text, f"{name} does not describe user confirmation"


def test_every_surface_binds_confirmation_to_the_submission():
    for name in DOCS:
        text = (ROOT / name).read_text(encoding="utf-8-sig").lower()
        assert "submission" in text, f"{name} does not say what the confirmation is bound to"


def test_no_surface_claims_a_signature_or_certificate():
    """A negation ("this is not a human signature") is fine; a positive claim is not."""
    forbidden = ("is a human signature", "is a digital signature", "provides cryptographic proof",
                 "certificate of authorship", "proves the user approved")
    for name in DOCS:
        text = (ROOT / name).read_text(encoding="utf-8-sig").lower()
        for phrase in forbidden:
            assert phrase not in text, f"{name} overclaims: {phrase}"


def test_no_surface_claims_the_check_stops_a_malicious_agent():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8-sig").lower()
    assert "not a sandbox" in text or "is not a sandbox" in text
    readme = (ROOT / "README.md").read_text(encoding="utf-8-sig").lower()
    assert "not a sandbox" in readme


def test_the_cli_documents_both_flags():
    study = (ROOT / "scripts" / "study.py").read_text(encoding="utf-8")
    assert "--trusted-code" in study
    assert "--consent" in study
    assert "exact submission" in study or "this exact submission" in study


def test_the_consent_token_is_derived_from_the_submission():
    from grade import consent_token

    a = consent_token("print(1)\n")
    b = consent_token("print(2)\n")
    assert a != b
    assert re.fullmatch(r"[0-9a-f]{16}", a)


def test_the_grade_record_states_what_the_token_is_not():
    text = (ROOT / "scripts" / "study.py").read_text(encoding="utf-8")
    assert "not a human signature" in text


def test_the_shell_boundary_is_stated():
    """The guard constrains this codebase's file access, not arbitrary shell commands."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8-sig").lower()
    assert "shell" in readme or "command" in readme
    findings = ROOT / ".release-audit" / "P2R-SECURITY-FINDINGS.json"
    if not findings.is_file():
        pytest.skip("the audit record is not part of the distributed package")
