"""Safe git subprocess wrappers with lockfile/binary filtering and diff chunking."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass

NOISY_BASENAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "Pipfile.lock", "Cargo.lock", "composer.lock", "Gemfile.lock",
    "go.sum", "flake.lock",
}
NOISY_SUFFIXES = (
    ".min.js", ".min.css", ".map", ".snap", ".png", ".jpg", ".jpeg",
    ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".woff", ".woff2",
    ".ttf", ".eot", ".mp4", ".mp3", ".pyc",
)
# Files reviewers care about most, used to prioritise chunks in huge PRs.
PRIORITY_HINTS = ("auth", "security", "crypto", "payment", "api", "db", "migration")


class GitError(RuntimeError):
    pass


@dataclass
class Commit:
    sha: str
    subject: str
    body: str = ""


def run_git(args: list[str], cwd: str | None = None) -> str:
    """Run a git command, returning stdout or raising GitError."""
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=120,
    )
    if proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def is_noisy_path(path: str) -> bool:
    base = path.rsplit("/", 1)[-1]
    return base in NOISY_BASENAMES or path.lower().endswith(NOISY_SUFFIXES)


def split_diff(diff: str) -> list[tuple[str, str]]:
    """Split a unified diff into (path, section) pairs."""
    sections: list[tuple[str, str]] = []
    parts = re.split(r"(?m)^(?=diff --git )", diff)
    for part in parts:
        if not part.strip():
            continue
        m = re.match(r"diff --git a/(.+?) b/(.+)", part)
        path = m.group(2).strip() if m else "unknown"
        sections.append((path, part))
    return sections


def filter_diff(diff: str) -> str:
    """Drop lockfile, minified and binary sections so they don't waste tokens."""
    kept = []
    for path, section in split_diff(diff):
        if is_noisy_path(path):
            continue
        if "Binary files" in section or "GIT binary patch" in section:
            continue
        kept.append(section)
    return "".join(kept)


def changed_files(diff: str) -> list[str]:
    return [path for path, _ in split_diff(diff)]


def chunk_diff(diff: str, max_chars: int = 60_000) -> str:
    """Cap a diff for the model, prioritising security-sensitive files first.

    Sections are ordered by priority hints, then truncated at a section
    boundary with an explicit note about what was omitted.
    """
    sections = split_diff(diff)
    if sum(len(s) for _, s in sections) <= max_chars:
        return diff

    def rank(item: tuple[str, str]) -> int:
        path = item[0].lower()
        return 0 if any(h in path for h in PRIORITY_HINTS) else 1

    ordered = sorted(sections, key=rank)
    out, used, omitted = [], 0, []
    for path, section in ordered:
        if used + len(section) <= max_chars:
            out.append(section)
            used += len(section)
        else:
            omitted.append(path)
    note = (
        f"\n[diff truncated for context budget; omitted {len(omitted)} file(s): "
        + ", ".join(omitted[:20]) + "]\n"
    )
    return "".join(out) + note


def staged_diff(cwd: str | None = None) -> str:
    return filter_diff(run_git(["diff", "--staged"], cwd=cwd))


def working_diff(cwd: str | None = None) -> str:
    return filter_diff(run_git(["diff", "HEAD"], cwd=cwd))


def branch_diff(base: str = "main", cwd: str | None = None) -> str:
    return filter_diff(run_git(["diff", f"{base}...HEAD"], cwd=cwd))


def range_diff(rev_range: str, cwd: str | None = None) -> str:
    return filter_diff(run_git(["diff", rev_range], cwd=cwd))


def commit_log(from_ref: str | None = None, to_ref: str = "HEAD",
               cwd: str | None = None) -> list[Commit]:
    rev = f"{from_ref}..{to_ref}" if from_ref else to_ref
    raw = run_git(
        ["log", rev, "--no-merges", "--pretty=format:%H%x1f%s%x1f%b%x1e"], cwd=cwd,
    )
    commits = []
    for record in raw.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        fields = record.split("\x1f")
        commits.append(Commit(
            sha=fields[0].strip(),
            subject=fields[1].strip() if len(fields) > 1 else "",
            body=fields[2].strip() if len(fields) > 2 else "",
        ))
    return commits
