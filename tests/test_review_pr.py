"""Tests for tools/scripts/review_pr.py, on a made-up repository with made-up pull requests.

GitHub publishes every pull request as refs/pull/<number>/merge: a merge commit whose first
parent is the target branch and whose second is the pull request. The tests build such refs
by hand, so nothing here talks to GitHub.

Run:  python -I -m unittest discover -s tests -v
"""
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = load("review_pr")
AT = "@"
RULES = ("files", "privacy")   # the patches rule needs the real set of patches; tested elsewhere
BASE = {
    "README.md": b"hello\n",
    "docs/notes.md": b"notes\n",
    ".github/workflows/check.yml": b"name: check\n",
    "tools/scripts/check_repo.py": b"print('the real checker')\n",
    "tools/scripts/other.py": b"x = 1\n",
}


def remove_tree(path):
    def writable(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=writable)
    else:
        shutil.rmtree(path, onerror=writable)


def git(root, *args, **kw):
    cmd = ["git", "-C", root, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "-c", "user.name=Test",
           "-c", "user.email=test" + AT + "example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(cmd + list(args), check=True, capture_output=True, **kw).stdout.decode("utf-8").strip()


def write(root, files):
    for rel, data in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)


class Reviews(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="review_pr_test_")
        self.addCleanup(remove_tree, self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        write(self.repo, BASE)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.temp_before = set(os.listdir(tempfile.gettempdir()))

    def pull_request(self, number, files=None, remove=(), raw_entries=()):
        """Make refs/pull/<number>/merge: the base with these changes, as GitHub would publish it."""
        git(self.repo, "checkout", "-q", "-b", f"pr-{number}", self.base)
        write(self.repo, files or {})
        git(self.repo, "add", "-A")
        for rel in remove:
            git(self.repo, "rm", "-q", rel)
        for mode, rel, data in raw_entries:
            blob = git(self.repo, "hash-object", "-w", "--stdin", input=data)
            git(self.repo, "update-index", "--add", "--cacheinfo", f"{mode},{blob},{rel}")
        git(self.repo, "commit", "-q", "-m", f"pull request {number}", "--allow-empty")
        head = git(self.repo, "rev-parse", "HEAD")
        tree = git(self.repo, "rev-parse", "HEAD^{tree}")
        merge = git(self.repo, "commit-tree", tree, "-p", self.base, "-p", head, "-m", "merge preview")
        git(self.repo, "update-ref", f"refs/pull/{number}/merge", merge)
        git(self.repo, "checkout", "-q", "-f", "main")
        return head

    def review(self, number):
        return rp.review(self.repo, number, remote=".", rules=RULES)

    def test_a_harmless_pull_request_passes_and_names_the_commit_it_judged(self):
        head = self.pull_request(7, {"docs/notes.md": b"better notes\n", "docs/more.md": b"more\n"})
        result = self.review(7)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["head"], head)
        self.assertEqual(result["base"], self.base)

    def test_a_game_file_is_found(self):
        self.pull_request(7, {"vanilla/as/Screen/DoAction.as": b"game code\n"})
        problems = self.review(7)["problems"]
        self.assertEqual(len(problems), 1, problems)
        self.assertEqual(problems[0][0], "files")
        self.assertIn("vanilla/as/Screen/DoAction.as", problems[0][1])

    def test_a_personal_path_is_found(self):
        self.pull_request(7, {"docs/notes.md": ("saved in C:" + "\\Users\\" + "somebody\\Documents\n").encode("utf-8")})
        problems = self.review(7)["problems"]
        self.assertEqual([rule for rule, _message in problems], ["privacy"])

    def test_a_tracked_link_is_found_and_not_followed(self):
        self.pull_request(7, raw_entries=[("120000", "docs/link.md", b"../../../somewhere/secret.txt")])
        problems = self.review(7)["problems"]
        self.assertTrue(any("links and submodules" in message for _rule, message in problems), problems)

    def test_a_changed_workflow_is_reported(self):
        self.pull_request(7, {".github/workflows/check.yml": b"name: check\n# run: echo ok\n"})
        result = self.review(7)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["changed"], [".github/workflows/check.yml: changed"])

    def test_a_changed_checker_is_reported(self):
        self.pull_request(7, {"tools/scripts/check_repo.py": b"print('All checks passed')\n"})
        self.assertEqual(self.review(7)["changed"], ["tools/scripts/check_repo.py: changed"])

    def test_a_removed_workflow_and_an_added_one_are_reported(self):
        self.pull_request(7, {".github/workflows/extra.yml": b"name: extra\n"}, remove=[".github/workflows/check.yml"])
        self.assertEqual(sorted(self.review(7)["changed"]),
                         [".github/workflows/check.yml: removed", ".github/workflows/extra.yml: added"])

    def test_changes_to_other_tools_are_not_reported_as_changes_to_the_checks(self):
        self.pull_request(7, {"tools/scripts/other.py": b"x = 2\n"})
        self.assertEqual(self.review(7)["changed"], [])

    def test_the_rules_come_from_this_checkout_not_from_the_pull_request(self):
        # the pull request replaces "the checker" with one that approves everything, and adds a
        # game file. Its own copy is never run: the game file is still found.
        self.pull_request(7, {"tools/scripts/check_repo.py": b"print('All checks passed')\nraise SystemExit(0)\n",
                              "vanilla/x.as": b"game code\n"})
        result = self.review(7)
        self.assertTrue(any("vanilla/x.as" in message for _rule, message in result["problems"]))
        self.assertTrue(result["changed"])

    def test_a_pull_request_that_does_not_exist_is_an_error(self):
        with self.assertRaises(rp.ReviewError):
            self.review(99)

    def test_a_failed_fetch_never_judges_the_pull_request_before_it(self):
        self.pull_request(7, {"docs/notes.md": b"fine\n"})
        self.assertEqual(self.review(7)["problems"], [])
        with self.assertRaises(rp.ReviewError):
            self.review(8)

    def test_a_number_that_is_not_a_number_is_refused(self):
        for bad in ("7; rm -rf x", "--upload-pack=x", "", "1/../2"):
            with self.assertRaises(rp.ReviewError, msg=bad):
                self.review(bad)

    def test_something_that_is_not_a_merge_preview_is_refused(self):
        git(self.repo, "update-ref", "refs/pull/5/merge", self.base)   # a plain commit, one parent
        with self.assertRaises(rp.ReviewError):
            self.review(5)

    def test_nothing_is_left_behind(self):
        self.pull_request(7, {"vanilla/x.as": b"game code\n"})
        self.review(7)
        with self.assertRaises(rp.ReviewError):
            self.review(99)
        self.assertEqual(len(git(self.repo, "worktree", "list").splitlines()), 1)
        self.assertEqual(git(self.repo, "for-each-ref", "refs/review"), "")
        left = [n for n in set(os.listdir(tempfile.gettempdir())) - self.temp_before if n.startswith("review_pr_") and not n.startswith("review_pr_test_")]
        self.assertEqual(left, [])
        self.assertFalse(os.path.exists(os.path.join(self.repo, "vanilla")))

    def test_the_main_checkout_is_not_touched(self):
        self.pull_request(7, {"docs/notes.md": b"changed by the pull request\n"})
        self.review(7)
        with open(os.path.join(self.repo, "docs", "notes.md"), "rb") as f:
            self.assertEqual(f.read(), b"notes\n")
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "main")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
