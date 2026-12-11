import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from grok_pr_architect import git_ops

DIFF = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1 +1 @@
-old
+new
diff --git a/package-lock.json b/package-lock.json
--- a/package-lock.json
+++ b/package-lock.json
@@ -1 +1 @@
-{}
+{"x": 1}
diff --git a/logo.png b/logo.png
Binary files a/logo.png and b/logo.png differ
"""


class TestGitOps(unittest.TestCase):
    def test_is_noisy_path(self):
        self.assertTrue(git_ops.is_noisy_path("package-lock.json"))
        self.assertTrue(git_ops.is_noisy_path("a/b/yarn.lock"))
        self.assertTrue(git_ops.is_noisy_path("img/logo.png"))
        self.assertFalse(git_ops.is_noisy_path("src/app.py"))

    def test_filter_diff_drops_lockfile_and_binary(self):
        filtered = git_ops.filter_diff(DIFF)
        self.assertIn("src/app.py", filtered)
        self.assertNotIn("package-lock.json", filtered)
        self.assertNotIn("logo.png", filtered)

    def test_changed_files(self):
        self.assertEqual(
            git_ops.changed_files(DIFF),
            ["src/app.py", "package-lock.json", "logo.png"],
        )

    def test_chunk_diff_caps_and_notes_omissions(self):
        big = "".join(
            f"diff --git a/src/f{i}.py b/src/f{i}.py\n" + ("+x\n" * 500)
            for i in range(10)
        )
        chunked = git_ops.chunk_diff(big, max_chars=2000)
        self.assertLess(len(chunked), len(big))
        self.assertIn("omitted", chunked)

    def test_chunk_diff_prioritises_security_files(self):
        filler = "diff --git a/src/plain.py b/src/plain.py\n" + ("+x\n" * 800)
        auth = "diff --git a/src/auth.py b/src/auth.py\n+secret_check()\n"
        chunked = git_ops.chunk_diff(filler + auth, max_chars=1000)
        self.assertIn("auth.py", chunked)

    def test_chunk_diff_small_unchanged(self):
        self.assertEqual(git_ops.chunk_diff(DIFF), DIFF)


if __name__ == "__main__":
    unittest.main()
