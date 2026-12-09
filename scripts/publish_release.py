"""Publish a verified tag build to GitHub Releases using the Actions token.

This script is intended to run only in the trusted, tag-triggered release workflow.
It updates the existing v0.1.0-beta.1 draft in place for the first v0.1.0 release.
Future version tags create their own release when no matching draft exists.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API = "https://api.github.com"
LEGACY_V010_DRAFT_TAG = "v0.1.0-beta.1"
LEGACY_V010_ASSETS = {
    "learning-workflow-v0.1.0-beta.1.zip",
    "learning-workflow-v0.1.0-beta.1.manifest.json",
}
TAG_PATTERN = re.compile(r"^v\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$")


class ReleaseError(RuntimeError):
    """A release cannot be published safely."""


def api_request(
    method: str,
    url: str,
    token: str,
    body: dict | bytes | None = None,
    content_type: str = "application/json",
):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Learning-Workflow-release",
    }
    data = None
    if isinstance(body, bytes):
        data = body
        headers["Content-Type"] = content_type
    elif body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=60) as response:
            raw = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ReleaseError(
            f"GitHub API {method} failed with HTTP {exc.code}: {detail[:1200]}"
        ) from exc
    except URLError as exc:
        raise ReleaseError(f"GitHub API connection failed: {exc.reason}") from exc
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"GitHub API {method} returned invalid JSON") from exc


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_output(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, check=False, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)} failed: {result.stderr.strip()[:500]}")
    return result.stdout.strip()


def release_notes(root: Path, tag: str) -> str:
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    version = tag.removeprefix("v")
    heading = re.compile(rf"^## \[{re.escape(version)}\].*$", re.M)
    match = heading.search(changelog)
    if not match:
        raise ReleaseError(f"CHANGELOG.md has no section for {tag}")
    next_heading = re.search(r"^## \[", changelog[match.end():], re.M)
    end = match.end() + next_heading.start() if next_heading else len(changelog)
    section = changelog[match.start():end].strip()
    if len(section) < 80:
        raise ReleaseError(f"CHANGELOG.md release notes for {tag} are unexpectedly short")
    return section


def verify_assets(release: dict, expected: dict[str, tuple[Path, bytes]]) -> None:
    by_name = {asset["name"]: asset for asset in release.get("assets", [])}
    for name, (path, data) in expected.items():
        asset = by_name.get(name)
        wanted_digest = f"sha256:{sha256(data)}"
        if asset is None:
            raise ReleaseError(f"release is missing asset {name}")
        if asset.get("size") != len(data):
            raise ReleaseError(f"release asset size mismatch: {name}")
        if asset.get("digest") != wanted_digest:
            raise ReleaseError(f"release asset SHA256 mismatch or unavailable: {name}")
    if set(by_name) != set(expected):
        raise ReleaseError(
            "release contains unexpected assets: "
            + ", ".join(sorted(set(by_name) - set(expected)))
        )


def publish(root: Path, dist: Path, repo: str, tag: str, token: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ReleaseError("GITHUB_REPOSITORY is not in owner/name form")
    if not TAG_PATTERN.fullmatch(tag):
        raise ReleaseError(f"unsafe release tag: {tag!r}")
    if not token:
        raise ReleaseError("GITHUB_TOKEN is missing")

    zip_path = dist / f"learning-workflow-{tag}.zip"
    manifest_path = dist / f"learning-workflow-{tag}.manifest.json"
    if not zip_path.is_file() or not manifest_path.is_file():
        raise ReleaseError("the expected ZIP or manifest is missing")

    zip_bytes = zip_path.read_bytes()
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if manifest.get("version") != tag:
        raise ReleaseError("manifest version does not match the tag")
    if manifest.get("release_status") != "DISTRIBUTABLE":
        raise ReleaseError("manifest is not stamped DISTRIBUTABLE")
    if manifest.get("licence_status") != "CONFIRMED":
        raise ReleaseError("manifest licence status is not CONFIRMED")
    if manifest.get("source_dirty") is not False or not manifest.get("source_commit"):
        raise ReleaseError("manifest is not bound to a clean committed source tree")

    head = git_output(root, "rev-parse", "HEAD")
    tagged_commit = git_output(root, "rev-parse", f"{tag}^{{commit}}")
    exact_tag = git_output(root, "describe", "--tags", "--exact-match", "HEAD")
    if head != tagged_commit or exact_tag != tag:
        raise ReleaseError("checked-out source is not the exact commit referenced by the release tag")
    if manifest["source_commit"] != head:
        raise ReleaseError("manifest source_commit does not match the tagged source commit")

    expected = {
        zip_path.name: (zip_path, zip_bytes),
        manifest_path.name: (manifest_path, manifest_bytes),
    }
    body = release_notes(root, tag)
    base = f"{API}/repos/{repo}"
    releases = api_request("GET", f"{base}/releases?per_page=100", token)
    same_tag = [item for item in releases if item.get("tag_name") == tag]

    if len(same_tag) > 1:
        raise ReleaseError(f"multiple releases already use tag {tag}")
    if same_tag and not same_tag[0].get("draft", True):
        verify_assets(same_tag[0], expected)
        if same_tag[0].get("prerelease") != ("-" in tag):
            raise ReleaseError("published release prerelease flag does not match its tag")
        return {
            "release_id": same_tag[0]["id"],
            "tag": tag,
            "url": same_tag[0].get("html_url"),
            "already_published": True,
            "assets": {name: sha256(data) for name, (_, data) in expected.items()},
        }

    release = same_tag[0] if same_tag else None
    if release is None and tag == "v0.1.0":
        legacy = [
            item for item in releases
            if item.get("draft") and item.get("tag_name") == LEGACY_V010_DRAFT_TAG
        ]
        if len(legacy) > 1:
            raise ReleaseError("multiple legacy v0.1.0-beta.1 drafts exist")
        if legacy:
            release = legacy[0]

    if release is None:
        created = api_request(
            "POST",
            f"{base}/releases",
            token,
            {
                "tag_name": tag,
                "target_commitish": "main",
                "name": f"Learning Workflow {tag}",
                "body": body,
                "draft": True,
                "prerelease": "-" in tag,
            },
        )
        release = created

    if not release.get("draft"):
        raise ReleaseError("the selected release is not a draft; refusing to overwrite it")

    allowed_names = set(expected)
    if tag == "v0.1.0":
        allowed_names |= LEGACY_V010_ASSETS
    current_assets = release.get("assets", [])
    unexpected = {asset["name"] for asset in current_assets} - allowed_names
    if unexpected:
        raise ReleaseError("draft has unexpected attachments: " + ", ".join(sorted(unexpected)))

    upload_base = release.get("upload_url", "").split("{", 1)[0]
    if not upload_base:
        raise ReleaseError("GitHub did not return a release asset upload URL")

    current_by_name = {asset["name"]: asset for asset in current_assets}
    for name, (path, data) in expected.items():
        current = current_by_name.get(name)
        wanted_digest = f"sha256:{sha256(data)}"
        if current and current.get("size") == len(data) and current.get("digest") == wanted_digest:
            continue
        if current:
            api_request("DELETE", f"{base}/releases/assets/{current['id']}", token)
        content_type = "application/zip" if name.endswith(".zip") else "application/json"
        url = f"{upload_base}?name={quote(name, safe='')}"
        api_request("POST", url, token, data, content_type=content_type)

    refreshed = api_request("GET", f"{base}/releases/{release['id']}", token)
    refreshed_by_name = {asset["name"]: asset for asset in refreshed.get("assets", [])}
    for name, (_, data) in expected.items():
        asset = refreshed_by_name.get(name)
        if not asset or asset.get("size") != len(data) or asset.get("digest") != f"sha256:{sha256(data)}":
            raise ReleaseError(f"uploaded asset did not verify: {name}")

    for asset in refreshed.get("assets", []):
        if asset["name"] in LEGACY_V010_ASSETS and asset["name"] not in expected:
            api_request("DELETE", f"{base}/releases/assets/{asset['id']}", token)

    api_request(
        "PATCH",
        f"{base}/releases/{release['id']}",
        token,
        {
            "tag_name": tag,
            "target_commitish": "main",
            "name": f"Learning Workflow {tag}",
            "body": body,
            "draft": False,
            "prerelease": "-" in tag,
        },
    )
    published = api_request("GET", f"{base}/releases/{release['id']}", token)
    if published.get("tag_name") != tag or published.get("draft") is not False:
        raise ReleaseError("release did not reach the expected published state")
    if published.get("prerelease") != ("-" in tag):
        raise ReleaseError("release prerelease flag is incorrect")
    verify_assets(published, expected)
    return {
        "release_id": published["id"],
        "tag": tag,
        "url": published.get("html_url"),
        "already_published": False,
        "assets": {name: sha256(data) for name, (_, data) in expected.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish a verified Learning Workflow release.")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dist", type=Path, default=Path("dist/release"))
    args = parser.parse_args()
    root = args.root.resolve()
    dist = args.dist if args.dist.is_absolute() else root / args.dist
    tag = os.environ.get("RELEASE_TAG", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN", "")
    try:
        result = publish(root, dist, repo, tag, token)
    except (ReleaseError, OSError, json.JSONDecodeError) as exc:
        print(f"RELEASE ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
