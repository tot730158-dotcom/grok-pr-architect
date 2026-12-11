"""xAI Grok API client (stdlib transport) plus deterministic mock fixtures."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

API_URL = "https://api.x.ai/v1/chat/completions"
FAST_MODEL = "grok-3-mini"   # diff triage, commit messages
DEEP_MODEL = "grok-3"        # architectural & security review

SYSTEM_PROMPTS = {
    "review": (
        "You are a senior code reviewer. Audit the diff for logic bugs, race "
        "conditions, security vulnerabilities and performance bottlenecks. "
        "Reply in GitHub-Flavored Markdown with exactly three sections: "
        "## Critical, ## Warning, ## Suggestion. Each finding: file, line "
        "context, why it matters, and a concrete fix. Write 'None.' under a "
        "section with no findings. Never invent files not in the diff."
    ),
    "changelog": (
        "You turn git commit subjects into polished release notes grouped "
        "under ## Features, ## Fixes, ## Performance, ## Breaking Changes. "
        "User-facing wording, no commit hashes, omit empty groups."
    ),
    "commit-msg": (
        "You write one Conventional Commit message (feat/fix/perf/refactor/"
        "docs/test/chore, optional scope) for the staged diff. Subject line "
        "<=72 chars, imperative mood, then a blank line and a short body "
        "explaining why. Output only the commit message."
    ),
    "explain": (
        "You explain a multi-file diff to reviewers: a short executive "
        "summary, a Mermaid flowchart of the changed components and data "
        "flow, the riskiest areas, and a reviewer checklist. Markdown only."
    ),
}


class XAIError(RuntimeError):
    pass


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) for budget decisions."""
    return max(1, len(text) // 4)


class XAIClient:
    """Chat-completions client for https://api.x.ai/v1 with retry/backoff."""

    def __init__(self, api_key: str | None = None, model: str = FAST_MODEL,
                 timeout: float = 60.0, max_retries: int = 3,
                 opener=None, sleep=time.sleep):
        self.api_key = api_key or os.environ.get("XAI_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self._opener = opener or urllib.request.urlopen
        self._sleep = sleep

    def chat(self, task: str, content: str, model: str | None = None) -> str:
        if not self.api_key:
            raise XAIError(
                "XAI_API_KEY is not set. Export it, or run with --mock to "
                "evaluate offline."
            )
        payload = json.dumps({
            "model": model or self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPTS[task]},
                {"role": "user", "content": content},
            ],
            "temperature": 0.2,
        }).encode()
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(
                API_URL, data=payload, method="POST",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with self._opener(request, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode())
                return data["choices"][0]["message"]["content"].strip()
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in (429, 500, 502, 503, 504) or attempt == self.max_retries:
                    raise XAIError(f"xAI API error {exc.code}: {exc.reason}") from exc
            except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
                last_error = exc
                if attempt == self.max_retries:
                    raise XAIError(f"xAI API request failed: {exc}") from exc
            self._sleep(min(2 ** attempt, 30))  # exponential backoff: 1s, 2s, 4s...
        raise XAIError(f"xAI API request failed: {last_error}")


MOCK_FIXTURES = {
    "review": """## Critical
- **Possible SQL injection** — user input appears to reach a query string
  without parameterisation. Use bound parameters and add a regression test.

## Warning
- **Unhandled error path** — a network call has no timeout or retry, so a
  hung upstream can stall the request handler indefinitely.
- **Missing input validation** — new parameters are trusted without bounds
  checks.

## Suggestion
- Extract the duplicated parsing logic into a shared helper.
- Add a unit test covering the empty-diff / empty-input edge case.""",
    "changelog": """## Features
- Grok-powered PR review, changelog, commit-message and explain commands
- Reusable GitHub Action for automated PR reviews

## Fixes
- Lockfiles and binary files are filtered out of review diffs

## Performance
- Diff chunking prioritises security-sensitive files in massive PRs""",
    "commit-msg": """feat(cli): add grok-pr review, changelog, commit-msg and explain commands

Wire the four subcommands to the xAI chat-completions API with a
deterministic --mock mode so reviewers can evaluate output formats
without an API key.""",
    "explain": """This change introduces the `grok-pr` CLI: git diffs are collected and
filtered locally, sent to xAI Grok for reasoning, and rendered as
structured Markdown for reviewers.

```mermaid
flowchart LR
    A[git diff / log] --> B[git_ops: filter + chunk]
    B --> C[xai_client: Grok reasoning]
    C --> D[formatter: Markdown report]
    D --> E[PR comment / step summary]
```

**Riskiest areas:** prompt-injection via diff content, API timeouts on
very large PRs, and accidental secret leakage into diffs.

### Reviewer checklist
- [ ] Mock mode produces the same output shape as live mode
- [ ] No secrets or `.env` files in the diff
- [ ] Retry/backoff behaviour covered by tests""",
}


class MockClient:
    """Deterministic offline client so anyone can evaluate without a key."""

    def __init__(self, model: str = FAST_MODEL):
        self.model = model

    def chat(self, task: str, content: str, model: str | None = None) -> str:
        return MOCK_FIXTURES[task]


def make_client(mock: bool, model: str):
    return MockClient(model=model) if mock else XAIClient(model=model)
