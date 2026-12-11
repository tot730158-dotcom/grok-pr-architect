"""grok-pr CLI: review, changelog, commit-msg and explain subcommands."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__, formatter, git_ops
from .xai_client import DEEP_MODEL, FAST_MODEL, XAIError, make_client

MOCK_COMMITS = [
    git_ops.Commit("0" * 40, "feat(cli): add grok-pr review and explain commands"),
    git_ops.Commit("1" * 40, "feat(action): publish reusable GitHub Action"),
    git_ops.Commit("2" * 40, "fix(git): filter lockfiles and binaries from diffs"),
    git_ops.Commit("3" * 40, "perf(diff): prioritise security files when chunking"),
]


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--mock", "--dry-run", action="store_true", dest="mock",
                   help="deterministic offline fixtures; no API key needed")
    p.add_argument("--model", default=None,
                   help=f"xAI model (default {FAST_MODEL}; deep review {DEEP_MODEL})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-pr",
        description="AI-powered PR architect, security reviewer & changelog "
                    "generator powered by xAI Grok.",
    )
    parser.add_argument("--version", action="version",
                        version=f"grok-pr {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("review", help="audit a diff (staged, branch or range)")
    _common(p)
    p.add_argument("--base", default=None, help="base ref, e.g. main (branch diff)")
    p.add_argument("--range", dest="rev_range", default=None,
                   help="commit range, e.g. HEAD~3..HEAD")
    p.add_argument("--deep", action="store_true",
                   help=f"use {DEEP_MODEL} for architectural/security review")

    p = sub.add_parser("changelog", help="release notes from commit history")
    _common(p)
    p.add_argument("--from", dest="from_ref", default=None, help="start ref/tag")
    p.add_argument("--to", dest="to_ref", default="HEAD", help="end ref (default HEAD)")
    p.add_argument("--version", default=None, help="version label, e.g. v0.1.0")

    p = sub.add_parser("commit-msg", help="Conventional Commit for staged changes")
    _common(p)
    p.add_argument("--apply", action="store_true",
                   help="commit staged changes with the generated message")

    p = sub.add_parser("explain", help="executive PR walkthrough + checklist")
    _common(p)
    p.add_argument("--base", default=None, help="base ref, e.g. main (branch diff)")
    return parser


def _diff_for(args) -> str:
    if getattr(args, "rev_range", None):
        return git_ops.range_diff(args.rev_range)
    if getattr(args, "base", None):
        return git_ops.branch_diff(args.base)
    diff = git_ops.staged_diff()
    return diff or git_ops.working_diff()


def _model_for(args) -> str:
    if args.model:
        return args.model
    if os.environ.get("GROK_PR_MODEL"):
        return os.environ["GROK_PR_MODEL"]
    if getattr(args, "deep", False):
        return DEEP_MODEL
    return FAST_MODEL


def run(args) -> str:
    model = _model_for(args)
    client = make_client(args.mock, model)

    if args.command == "review":
        diff = git_ops.chunk_diff(_diff_for(args))
        if not diff.strip() and not args.mock:
            return "No diff to review. Stage changes or pass --base/--range.\n"
        body = client.chat("review", diff or "(mock diff)", model=model)
        return formatter.format_review(body, model, mock=args.mock)

    if args.command == "changelog":
        try:
            commits = git_ops.commit_log(args.from_ref, args.to_ref)
        except git_ops.GitError:
            commits = []
        if args.mock and not commits:
            commits = MOCK_COMMITS
        if args.mock:
            # Deterministic grouping of real (or fixture) commits.
            return formatter.format_changelog(commits, version=args.version)
        listing = "\n".join(f"- {c.subject}" for c in commits)
        body = client.chat("changelog", listing, model=model)
        title = f"# Changelog — {args.version}" if args.version else "# Changelog"
        return f"{title}\n\n{body.strip()}\n"

    if args.command == "commit-msg":
        diff = git_ops.chunk_diff(git_ops.staged_diff())
        if not diff.strip() and not args.mock:
            return "Nothing staged. Run `git add` first.\n"
        message = client.chat("commit-msg", diff or "(mock diff)", model=model)
        if args.apply:
            if args.mock:
                return message + "\n\n(--mock: not committed)\n"
            git_ops.run_git(["commit", "-m", message])
            return message + "\n\nCommitted.\n"
        return message + "\n"

    if args.command == "explain":
        diff = git_ops.chunk_diff(_diff_for(args))
        files = git_ops.changed_files(diff)
        body = client.chat("explain", diff or "(mock diff)", model=model)
        return formatter.format_explain(body, files, model, mock=args.mock)

    raise ValueError(f"unknown command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        output = run(args)
    except (XAIError, git_ops.GitError) as exc:
        print(f"grok-pr: {exc}", file=sys.stderr)
        return 1
    if sys.stdout.isatty():
        output = formatter.colorize(output)
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
