"""Self-test for the release verifiers: a clean artifact must pass, a tampered one must fail.

This exists because the CI step that was meant to prove tamper detection modified the
working tree instead of the archive, so the archive stayed intact, the verifier
correctly returned PASS, and CI would have failed for the wrong reason.

Two verifiers must agree:
  * ``build_release.check``      — the builder's own round-trip check
  * ``verify_release.verify``    — the independent artifact scanner

Usage:
    python scripts/selftest_artifact.py <artifact.zip> <manifest.json>
Exit codes: 0 both verifiers behaved correctly, 1 otherwise, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_release
import verify_release


def tamper(archive: Path, target: str) -> Path:
    """Copy the archive, flipping one byte inside one entry, so only the digest changes."""
    rewritten = archive.with_name(archive.stem + "-tampered" + archive.suffix)
    changed = False
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(rewritten, "w") as destination:
        for info in source.infolist():
            body = source.read(info.filename)
            if info.filename == target and body:
                mutated = bytearray(body)
                # Flip a byte in the middle: same length, different digest.
                index = len(mutated) // 2
                mutated[index] = mutated[index] ^ 0x01
                body = bytes(mutated)
                changed = True
            destination.writestr(info, body)
    if not changed:
        raise SystemExit(f"could not tamper: entry {target!r} missing or empty")
    return rewritten


def run(archive: Path, manifest: Path, *, target: str | None = None) -> dict:
    if not archive.is_file():
        raise SystemExit(f"missing archive: {archive}")
    if not manifest.is_file():
        raise SystemExit(f"missing manifest: {manifest}")

    data = json.loads(manifest.read_text(encoding="utf-8"))
    names = sorted(name for name in data["files"] if name != verify_release.EMBEDDED_MANIFEST)
    subject = target or next((n for n in names if n.upper().startswith("README")), names[0])

    clean_build = build_release.check(archive, manifest)
    clean_verify = verify_release.verify(archive, manifest)
    tampered_archive = tamper(archive, subject)
    try:
        tampered_build = build_release.check(tampered_archive, manifest)
        tampered_verify = verify_release.verify(tampered_archive, manifest)
    finally:
        tampered_archive.unlink(missing_ok=True)

    checks = [
        {"name": "clean artifact passes build_release.check", "ok": clean_build["verdict"] == "PASS"},
        {"name": "clean artifact passes verify_release.verify", "ok": clean_verify["verdict"] == "PASS"},
        {"name": "tampered artifact fails build_release.check", "ok": tampered_build["verdict"] == "FAIL"},
        {"name": "tampered artifact fails verify_release.verify", "ok": tampered_verify["verdict"] == "FAIL"},
        {
            "name": "the failure is a content mismatch, not an unrelated error",
            "ok": any(item["kind"] == "content_mismatch" for item in tampered_verify["violations"]),
        },
    ]
    return {
        "schema": "learning-workflow/artifact-selftest@1",
        "archive": archive.name,
        "tampered_entry": subject,
        "checks": checks,
        "tampered_violations": [item["kind"] for item in tampered_verify["violations"]],
        "verdict": "PASS" if all(check["ok"] for check in checks) else "FAIL",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Prove the verifiers detect artifact tampering.")
    parser.add_argument("archive")
    parser.add_argument("manifest")
    parser.add_argument("--entry", default=None, help="entry to tamper with")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    report = run(Path(args.archive), Path(args.manifest), target=args.entry)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"tampered_entry={report['tampered_entry']} verdict={report['verdict']}")
        for check in report["checks"]:
            print(f"  {'OK ' if check['ok'] else 'FAIL'} {check['name']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
