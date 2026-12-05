"""Publish the validated HACS package from a successful GitHub Actions run."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def stable_version(tag):
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", tag):
        return tuple(map(int, tag.split(".")))
    return ()


def ensure_tag(version, commit):
    # A normal push creates a missing tag and refuses to move a conflicting tag.
    # An annotated tag that already points at the tested commit can also be used.
    tags = subprocess.check_output(["git", "tag", "--points-at", commit], text=True).splitlines()
    if version not in tags:
        subprocess.run(["git", "push", "origin", f"{commit}:refs/tags/{version}"], check=True)


def publish(directory, commit, version):
    subprocess.run(["sha256sum", "--check", "SHA256SUMS"], cwd=directory, check=True)
    if json.loads((directory / "release.json").read_text())["version"] != version:
        raise ValueError("Release artifact version differs from the checked-out manifest")
    stable = stable_version(version)
    pages = json.loads(gh("api", "--paginate", "--slurp", "repos/{owner}/{repo}/releases?per_page=100"))
    releases = [release for page in pages for release in page]
    published_versions = (stable_version(r["tag_name"]) for r in releases if not r["draft"] and not r["prerelease"])
    if stable and max(published_versions, default=()) > stable:
        print(f"A newer stable release than {version} is already published.")
        return

    existing = next((r for r in releases if r["tag_name"] == version), None)
    if existing and not existing["draft"]:
        if stable and (existing["prerelease"] or gh("release", "view", "--json", "tagName", "--jq", ".tagName") != version):
            gh("release", "edit", version, "--prerelease=false", "--latest")
        print(f"ESP Deck {version} is already published.")
        return

    ensure_tag(version, commit)
    if not existing:
        gh("release", "create", version, "--verify-tag", "--target", commit, "--draft",
           "--title", f"ESP Deck {version}", "--generate-notes")

    # A retry can complete a partial draft upload before the release becomes public.
    assets = [str(directory / name) for name in ("esp_deck.zip", "SHA256SUMS", "release.json")]
    gh("release", "upload", version, *assets, "--clobber")
    flags = ["--prerelease=false", "--latest"] if stable else ["--prerelease", "--latest=false"]
    print(gh("release", "edit", version, "--draft=false", "--target", commit, *flags))


if __name__ == "__main__":
    manifest = Path(__file__).resolve().parents[1] / "custom_components/esp_deck/manifest.json"
    publish(Path(sys.argv[1]), os.environ["GITHUB_SHA"], json.loads(manifest.read_text())["version"])
