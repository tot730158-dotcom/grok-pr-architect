import io
import json
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from grok_pr_architect.xai_client import (
    MockClient, XAIClient, XAIError, estimate_tokens, make_client,
)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def ok_response(text="hello"):
    body = json.dumps(
        {"choices": [{"message": {"content": text}}]}
    ).encode()
    return FakeResponse(body)


class TestMockClient(unittest.TestCase):
    def test_all_tasks_deterministic(self):
        client = MockClient()
        for task in ("review", "changelog", "commit-msg", "explain"):
            first = client.chat(task, "anything")
            self.assertTrue(first)
            self.assertEqual(first, client.chat(task, "different input"))

    def test_review_fixture_has_severities(self):
        body = MockClient().chat("review", "")
        for section in ("## Critical", "## Warning", "## Suggestion"):
            self.assertIn(section, body)

    def test_make_client(self):
        self.assertIsInstance(make_client(True, "grok-3-mini"), MockClient)
        self.assertIsInstance(make_client(False, "grok-3-mini"), XAIClient)


class TestXAIClient(unittest.TestCase):
    def test_missing_key_raises(self):
        client = XAIClient(api_key="", opener=lambda *a, **k: ok_response())
        with self.assertRaises(XAIError):
            client.chat("review", "diff")

    def test_success_parses_content(self):
        seen = {}

        def opener(request, timeout=None):
            seen["url"] = request.full_url
            seen["auth"] = request.headers.get("Authorization")
            return ok_response("  review body  ")

        client = XAIClient(api_key="test-key", opener=opener)
        self.assertEqual(client.chat("review", "diff"), "review body")
        self.assertEqual(seen["url"], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(seen["auth"], "Bearer test-key")

    def test_retries_on_429_then_succeeds(self):
        calls = {"n": 0}
        sleeps = []

        def opener(request, timeout=None):
            calls["n"] += 1
            if calls["n"] < 3:
                raise urllib.error.HTTPError(
                    request.full_url, 429, "rate limited", {}, None)
            return ok_response("ok")

        client = XAIClient(api_key="k", opener=opener, sleep=sleeps.append)
        self.assertEqual(client.chat("review", "d"), "ok")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(sleeps, [1, 2])  # exponential backoff

    def test_no_retry_on_401(self):
        def opener(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 401, "unauthorized", {}, None)

        client = XAIClient(api_key="k", opener=opener, sleep=lambda s: None)
        with self.assertRaises(XAIError):
            client.chat("review", "d")

    def test_estimate_tokens(self):
        self.assertGreaterEqual(estimate_tokens("x" * 400), 100)


if __name__ == "__main__":
    unittest.main()
