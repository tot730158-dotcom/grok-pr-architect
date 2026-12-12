# grok-pr-architect

[![CI](https://github.com/tot730158-dotcom/grok-pr-architect/actions/workflows/ci.yml/badge.svg)](https://github.com/tot730158-dotcom/grok-pr-architect/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

**AI-powered Pull Request Architect, Security Reviewer & Changelog Generator,
powered by [xAI Grok](https://x.ai/).**

`grok-pr` turns any git diff into a severity-ranked security/architecture
review, a polished changelog, a Conventional Commit message, or an executive
PR walkthrough — in seconds, from your terminal or as a reusable GitHub
Action. Zero runtime dependencies: the core transport is pure Python standard
library, so it installs instantly anywhere Python 3.10+ runs.

## Why this exists

Code review is where senior-engineer time goes, and where security bugs slip
through. Grok's fast reasoning and large context window make whole-PR impact
analysis practical: instead of reviewing file-by-file, `grok-pr` filters the
noise (lockfiles, binaries, minified assets), prioritises security-sensitive
files, chunks massive diffs to a context budget, and asks Grok to reason
across the change as a whole.

```mermaid
flowchart LR
    A[git diff / log] --> B[git_ops<br/>filter lockfiles + binaries<br/>prioritise + chunk]
    B --> C[xai_client<br/>api.x.ai/v1<br/>grok-3-mini / grok-3]
    C --> D[formatter<br/>severity-ranked Markdown]
    D --> E[terminal]
    D --> F[PR comment]
    D --> G[GITHUB_STEP_SUMMARY]
```

## 30-second quickstart (no API key)

Every command has a deterministic `--mock` mode with realistic fixtures, so
you can evaluate the exact output formats before wiring up a key:

```bash
git clone https://github.com/tot730158-dotcom/grok-pr-architect
cd grok-pr-architect
pip install -e .

git add -A   # stage something to review
grok-pr review --mock       # severity-ranked review
grok-pr changelog --mock    # grouped release notes
grok-pr commit-msg --mock   # Conventional Commit message
grok-pr explain --mock      # walkthrough + Mermaid + reviewer checklist
```

## Real usage with xAI Grok

Get a key from [console.x.ai](https://console.x.ai/), then:

```bash
export XAI_API_KEY=xai-your-key-here

# Fast triage of staged changes (grok-3-mini by default)
grok-pr review

# Deep architectural + security review of a branch (grok-3)
grok-pr review --base main --deep

# Review a commit range
grok-pr review --range HEAD~3..HEAD --model grok-3

# Release notes between tags
grok-pr changelog --from v0.1.0 --to HEAD --version v0.2.0

# Generate a Conventional Commit message, and optionally commit with it
grok-pr commit-msg
grok-pr commit-msg --apply

# Executive walkthrough for reviewers
grok-pr explain --base main
```

| Command | What it does | Default model |
|---|---|---|
| `grok-pr review` | Logic, race-condition, security and performance audit; `Critical` / `Warning` / `Suggestion` Markdown ready for PR comments | `grok-3-mini` (`--deep` → `grok-3`) |
| `grok-pr changelog` | Commit history → Keep-a-Changelog / GitHub Release notes grouped into Features, Fixes, Performance, Breaking Changes | `grok-3-mini` |
| `grok-pr commit-msg` | Staged diff → Conventional Commit message, `--apply` commits directly | `grok-3-mini` |
| `grok-pr explain` | Multi-file diff → executive summary, Mermaid diagram, reviewer checklist | `grok-3-mini` |

All commands accept `--mock`/`--dry-run` and `--model`. The client calls
`https://api.x.ai/v1/chat/completions` with exponential-backoff retries on
429/5xx and a hard timeout. Optional `httpx`/`openai` extras are declared for
users who prefer those transports; they are never required.

## GitHub Action

Add automated Grok reviews to any repository:

```yaml
name: Grok PR Review
on: [pull_request]

permissions:
  contents: read
  pull-requests: write

jobs:
  grok-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: tot730158-dotcom/grok-pr-architect@v0.1.0
        with:
          api-key: ${{ secrets.XAI_API_KEY }}
          model: grok-3        # or grok-3-mini for fast triage
          # base-ref: main     # defaults to the PR base branch
```

The review is written to `$GITHUB_STEP_SUMMARY` and posted as a PR comment
when a token is available. Without an `api-key`, the action runs in `--mock`
mode so forks and first-time setups never break CI. This repository
dogfoods the action on its own PRs
([`grok-self-review.yml`](.github/workflows/grok-self-review.yml)).

## Development

```bash
pip install -e .
python3 -m unittest discover -s tests -v
```

Tests cover diff parsing, lockfile/binary filtering, chunk prioritisation,
mock fixtures, HTTP retry/backoff, changelog grouping and every CLI
subcommand against a real git repository. CI runs the suite on Python
3.10–3.12 plus a `--mock` CLI smoke test on every push and PR.

## Why Grok + Roadmap for Grok for Builders

Grok is the right engine for this tool for two concrete reasons. First,
**reasoning speed**: `grok-3-mini` triages a diff fast enough to run on every
push and every local commit, which is the only way automated review becomes a
habit instead of a bottleneck. Second, **context window**: real PRs span
dozens of files, and the bugs that matter — a changed auth helper breaking a
caller three directories away, a migration invalidating a query — only appear
when the model sees the change as a whole. `grok-pr-architect` is built
around that: noise filtering and security-first chunking exist precisely so
the context budget is spent on cross-file reasoning, not lockfiles.

With **Grok for Builders** support, the roadmap is:

1. **Multi-repo AST context indexing** — index call graphs and symbol
   definitions across repositories so reviews reason about whole-system
   impact, not just the diff.
2. **Automated security patch PRs** — turn `Critical` findings into tested,
   minimal fix pull requests instead of comments alone.
3. **GitHub Marketplace adoption** — publish the Action on the Marketplace
   with per-repo configuration, severity thresholds and review policies, so
   any team can add Grok review in two lines of YAML.
4. **Review quality evals** — a public benchmark of seeded-bug PRs to measure
   precision/recall per model and keep prompts honest.

## Related tools

Hosted versions of related developer tools on Apify:

- [Grok PR Review](https://apify.com/ttt_823/grok-pr-review) — hosted API version of this project's PR review, no local install needed.
- [AI Readiness & llms.txt Fix Kit](https://apify.com/ttt_823/ai-readiness-llms-fix-kit) — audits a domain for AI-crawler readiness and generates llms.txt / robots.txt fixes.
- [Pricing & Changelog Monitor](https://apify.com/ttt_823/pricing-changelog-monitor) — watches pricing and changelog pages for changes across a watchlist.
- [Docs to RAG Chunks](https://apify.com/ttt_823/docs-to-rag-chunks) — turns documentation pages into heading-aware chunks for RAG ingestion.

## License

[MIT](LICENSE) © tot730158-dotcom
