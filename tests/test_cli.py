import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from grok_pr_architect.cli import build_parser, main, run


class TestCliParsing(unittest.TestCase):
    def test_subcommands_parse(self):
        parser = build_parser()
        for argv in (
            ["review", "--mock"],
            ["review", "--base", "main", "--deep"],
            ["changelog", "--from", "v0.1.0", "--mock"],
            ["commit-msg", "--mock"],
            ["explain", "--dry-run"],
        ):
            args = parser.parse_args(argv)
            self.assertEqual(args.command, argv[0])

    def test_model_default_and_deep(self):
        from grok_pr_architect.cli import _model_for
        parser = build_parser()
        self.assertEqual(_model_for(parser.parse_args(["review"])), "grok-3-mini")
        self.assertEqual(
            _model_for(parser.parse_args(["review", "--deep"])), "grok-3")
        self.assertEqual(
            _model_for(parser.parse_args(["review", "--model", "grok-3"])),
            "grok-3")


class TestCliMockInRepo(unittest.TestCase):
    """Run every subcommand in --mock mode against a real git repo."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1"}
        for cmd in (
            ["git", "init", "-b", "main"],
            ["git", "config", "user.email", "test@example.com"],
            ["git", "config", "user.name", "Test"],
        ):
            subprocess.run(cmd, cwd=self.repo, env=env, check=True,
                           capture_output=True)
        with open(os.path.join(self.repo, "app.py"), "w") as fh:
            fh.write("print('hello')\n")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "feat: initial app"],
                       cwd=self.repo, check=True, capture_output=True)
        with open(os.path.join(self.repo, "app.py"), "a") as fh:
            fh.write("print('world')\n")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        self.cwd = os.getcwd()
        os.chdir(self.repo)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def _run(self, argv):
        return run(build_parser().parse_args(argv))

    def test_review_mock(self):
        out = self._run(["review", "--mock"])
        self.assertIn("# Grok PR Review", out)
        self.assertIn("## Critical", out)

    def test_changelog_mock(self):
        out = self._run(["changelog", "--mock", "--version", "v0.1.0"])
        self.assertIn("## Features", out)

    def test_commit_msg_mock_no_apply(self):
        out = self._run(["commit-msg", "--mock", "--apply"])
        self.assertIn("feat(cli):", out)
        self.assertIn("not committed", out)

    def test_explain_mock(self):
        out = self._run(["explain", "--mock"])
        self.assertIn("```mermaid", out)
        self.assertIn("Reviewer checklist", out)

    def test_main_exit_code(self):
        self.assertEqual(main(["review", "--mock"]), 0)


if __name__ == "__main__":
    unittest.main()
