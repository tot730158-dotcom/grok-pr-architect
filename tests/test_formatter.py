import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from grok_pr_architect import formatter
from grok_pr_architect.git_ops import Commit


class TestFormatter(unittest.TestCase):
    def test_format_review_guarantees_sections(self):
        out = formatter.format_review("## Critical\n- bug", "grok-3", mock=False)
        for section in ("## Critical", "## Warning", "## Suggestion"):
            self.assertIn(section, out)
        self.assertIn("grok-3", out)

    def test_group_commits(self):
        commits = [
            Commit("a", "feat(cli): add review"),
            Commit("b", "fix(git): filter lockfiles"),
            Commit("c", "perf(diff): chunk faster"),
            Commit("d", "feat!: drop python 3.9"),
            Commit("e", "docs: update readme"),
            Commit("f", "chore: tidy"),
        ]
        grouped = formatter.group_commits(commits)
        self.assertEqual(grouped["Features"], ["add review"])
        self.assertEqual(grouped["Fixes"], ["filter lockfiles"])
        self.assertEqual(grouped["Performance"], ["chunk faster"])
        self.assertEqual(grouped["Breaking Changes"], ["drop python 3.9"])

    def test_format_changelog(self):
        out = formatter.format_changelog(
            [Commit("a", "feat: x"), Commit("b", "fix: y")], version="v0.1.0")
        self.assertIn("# Changelog — v0.1.0", out)
        self.assertIn("## Features", out)
        self.assertIn("## Fixes", out)
        self.assertNotIn("## Performance", out)

    def test_mermaid_from_files(self):
        out = formatter.mermaid_from_files(["src/a.py", "src/b.py"])
        self.assertIn("```mermaid", out)
        self.assertIn("src/a.py", out)

    def test_format_explain_adds_diagram_and_checklist(self):
        out = formatter.format_explain("Summary.", ["src/a.py"], "grok-3-mini",
                                       mock=True)
        self.assertIn("```mermaid", out)
        self.assertIn("Reviewer checklist", out)

    def test_colorize(self):
        out = formatter.colorize("## Critical\n- x")
        self.assertIn("\033[31m", out)


if __name__ == "__main__":
    unittest.main()
