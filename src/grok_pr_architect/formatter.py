"""Terminal + GitHub-Flavored Markdown formatting for grok-pr output."""

from __future__ import annotations

import re

from .git_ops import Commit

GROUPS = [
    ("feat", "Features"), ("fix", "Fixes"), ("perf", "Performance"),
    ("breaking", "Breaking Changes"),
]
_CONVENTIONAL = re.compile(r"^(\w+)(?:\(([^)]+)\))?(!)?:\s*(.+)$")


def format_review(body: str, model: str, mock: bool = False) -> str:
    """Wrap a review body, guaranteeing the three severity sections exist."""
    for section in ("Critical", "Warning", "Suggestion"):
        if f"## {section}" not in body:
            body += f"\n\n## {section}\nNone."
    badge = "mock" if mock else model
    return f"# Grok PR Review\n\n_Model: `{badge}`_\n\n{body.strip()}\n"


def group_commits(commits: list[Commit]) -> dict[str, list[str]]:
    """Group commits into Features/Fixes/Performance/Breaking Changes."""
    grouped: dict[str, list[str]] = {name: [] for _, name in GROUPS}
    for commit in commits:
        m = _CONVENTIONAL.match(commit.subject)
        breaking = bool(m and m.group(3)) or "BREAKING CHANGE" in commit.body
        if breaking:
            text = m.group(4) if m else commit.subject
            grouped["Breaking Changes"].append(text)
            continue
        kind = m.group(1).lower() if m else ""
        name = dict(GROUPS).get(kind)
        if name:
            grouped[name].append(m.group(4))
        elif kind not in ("docs", "test", "chore", "ci", "style", "refactor"):
            grouped["Features"].append(commit.subject)
    return {k: v for k, v in grouped.items() if v}


def format_changelog(commits: list[Commit], version: str | None = None) -> str:
    grouped = group_commits(commits)
    title = f"# Changelog — {version}" if version else "# Changelog"
    if not grouped:
        return f"{title}\n\nNo user-facing changes.\n"
    lines = [title, ""]
    for _, name in GROUPS:
        if name in grouped:
            lines.append(f"## {name}")
            lines += [f"- {item}" for item in grouped[name]]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def mermaid_from_files(files: list[str]) -> str:
    """Build a small Mermaid flowchart from changed file paths."""
    lines = ["```mermaid", "flowchart LR"]
    if not files:
        lines.append("    A[no changed files]")
    for i, path in enumerate(files[:12]):
        node = f"F{i}"
        label = path.replace('"', "'")
        lines.append(f'    {node}["{label}"]')
        if i:
            lines.append(f"    F{i - 1} --> {node}")
    if len(files) > 12:
        lines.append(f'    MORE["+{len(files) - 12} more files"]')
    lines.append("```")
    return "\n".join(lines)


def reviewer_checklist(files: list[str]) -> str:
    items = [
        "Behaviour change matches the PR description",
        "No secrets, tokens or `.env` files in the diff",
        "Tests cover the new/changed paths",
    ]
    if any("test" in f for f in files):
        items.append("New tests fail without the change and pass with it")
    if any(f.endswith((".yml", ".yaml")) for f in files):
        items.append("Workflow permissions are least-privilege")
    return "### Reviewer checklist\n" + "\n".join(f"- [ ] {i}" for i in items)


def format_explain(body: str, files: list[str], model: str,
                   mock: bool = False) -> str:
    badge = "mock" if mock else model
    parts = [f"# PR Walkthrough\n\n_Model: `{badge}`_\n", body.strip()]
    if "```mermaid" not in body:
        parts += ["\n## Changed components\n", mermaid_from_files(files)]
    if "Reviewer checklist" not in body:
        parts += ["\n", reviewer_checklist(files)]
    return "\n".join(parts).rstrip() + "\n"


def colorize(markdown: str) -> str:
    """Add ANSI colour to headings/severities for terminal output."""
    out = []
    for line in markdown.splitlines():
        if line.startswith("## Critical"):
            line = f"\033[31m{line}\033[0m"
        elif line.startswith("## Warning"):
            line = f"\033[33m{line}\033[0m"
        elif line.startswith("#"):
            line = f"\033[1m{line}\033[0m"
        out.append(line)
    return "\n".join(out)
