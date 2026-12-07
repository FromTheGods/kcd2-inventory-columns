"""Tests for tools/scripts/review_pr.py, on a made-up repository with made-up pull requests.

GitHub publishes every pull request twice: refs/pull/<n>/head is its latest commit, and
refs/pull/<n>/merge is a merge commit whose first parent is the target branch and whose second
is that latest commit. The tests build such refs by hand, so nothing here talks to GitHub.
The made-up repository is its own "remote" (the remote is given as ".").

Run:  python -I -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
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
ZIP = b"PK\x03\x04" + b"\0" * 20
BASE = {
    "README.md": b"hello\n",
    "build.py": b"VERSION = '1'\n",
    "docs/notes.md": b"notes\n",
    ".github/workflows/check.yml": b"name: check\n",
    "tests/test_x.py": b"x = 1\n",
    "tools/scripts/check_repo.py": b"print('the real checker')\n",
    "tools/scripts/gen_stats.py": b"x = 1\n",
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


class MadeUpRepo(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="review_pr_test_")
        self.addCleanup(remove_tree, self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        write(self.repo, BASE)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.files_before = self.files_on_disk()

    def files_on_disk(self):
        found = []
        for d, dirs, names in os.walk(self.repo):
            if ".git" in dirs:
                dirs.remove(".git")
            found += [os.path.relpath(os.path.join(d, n), self.repo) for n in names]
        return sorted(found)

    def pull_request(self, number, files=None, remove=(), raw_entries=(), own=False, preview=True):
        """Publish pull request <number> the way GitHub does: the base with these changes.

        own=True leaves a branch for it on the "remote", as a maintainer's branch would have.
        """
        git(self.repo, "checkout", "-q", "-b", f"work-{number}", self.base)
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
        git(self.repo, "update-ref", f"refs/pull/{number}/head", head)
        if preview:
            merge = git(self.repo, "commit-tree", tree, "-p", self.base, "-p", head, "-m", "merge preview")
            git(self.repo, "update-ref", f"refs/pull/{number}/merge", merge)
        git(self.repo, "checkout", "-q", "-f", "main")
        if not own:
            git(self.repo, "branch", "-q", "-D", f"work-{number}")
        return head

    def review(self, number, **kw):
        return rp.review(self.repo, number, remote=".", rules=RULES, **kw)


class Reviews(MadeUpRepo):
    def test_a_harmless_pull_request_passes_and_names_the_commit_it_judged(self):
        head = self.pull_request(7, {"docs/notes.md": b"better notes\n", "docs/more.md": b"more\n"})
        result = self.review(7)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["head"], head)
        self.assertEqual(result["base"], self.base)
        self.assertFalse(result["own"])
        self.assertEqual(result["files"], len(BASE) + 1)

    def test_a_game_file_is_found(self):
        self.pull_request(7, {"vanilla/as/Screen/DoAction.as": b"game code\n"})
        problems = self.review(7)["problems"]
        self.assertEqual(len(problems), 1, problems)
        self.assertEqual(problems[0][0], "files")
        self.assertIn("vanilla/as/Screen/DoAction.as", problems[0][1])

    def test_a_personal_path_is_found(self):
        self.pull_request(7, {"docs/notes.md": ("saved in C:" + "\\Users\\" + "somebody\\Documents\n").encode("utf-8")})
        self.assertEqual([rule for rule, _message in self.review(7)["problems"]], ["privacy"])

    def test_a_tracked_link_is_found_and_not_followed(self):
        self.pull_request(7, raw_entries=[("120000", "docs/link.md", b"../../../somewhere/secret.txt")])
        problems = self.review(7)["problems"]
        self.assertTrue(any("links and submodules" in message for _rule, message in problems), problems)

    def test_two_names_that_differ_only_in_capitals_are_both_read(self):
        # on Windows a checkout keeps only one of the two; the bad one must still be seen
        self.pull_request(7, raw_entries=[("100644", "docs/ZZ.md", ZIP), ("100644", "docs/zz.md", b"harmless\n")])
        messages = [message for _rule, message in self.review(7)["problems"]]
        self.assertTrue(any("differ only in capitals" in m for m in messages), messages)
        self.assertTrue(any("docs/ZZ.md: is not plain UTF-8 text" in m for m in messages), messages)

    def test_a_file_set_up_for_a_git_filter_is_read_as_it_is_stored(self):
        # .gitattributes asking for the lfs filter, plus a pointer file: nothing may run a filter
        pointer = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"0" * 64 + b"\nsize 999999\n"
        self.pull_request(7, raw_entries=[("100644", ".gitattributes", b"docs/big.md filter=lfs\n"),
                                          ("100644", "docs/big.md", pointer)])
        messages = [message for _rule, message in self.review(7)["problems"]]
        self.assertTrue(any(m.startswith(".gitattributes:") for m in messages), messages)
        hooks = os.path.join(self.repo, ".git", "hooks")
        installed = [n for n in (os.listdir(hooks) if os.path.isdir(hooks) else []) if not n.endswith(".sample")]
        self.assertEqual(installed, [], "the review installed a git hook")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "lfs")))

    def test_nothing_of_the_pull_request_is_written_to_a_folder(self):
        self.pull_request(7, {"vanilla/x.as": b"game code\n", "docs/new.md": b"new\n"})
        self.review(7)
        self.assertEqual(self.files_on_disk(), self.files_before)
        self.assertEqual(len(git(self.repo, "worktree", "list").splitlines()), 1)

    def test_the_rules_come_from_this_checkout_not_from_the_pull_request(self):
        # the pull request replaces "the checker" with one that approves everything, and adds a
        # game file. Its own copy is never run: the game file is still found.
        self.pull_request(7, {"tools/scripts/check_repo.py": b"print('All checks passed')\nraise SystemExit(0)\n",
                              "vanilla/x.as": b"game code\n"})
        result = self.review(7)
        self.assertTrue(any("vanilla/x.as" in message for _rule, message in result["problems"]))
        self.assertIn("tools/scripts/check_repo.py: changed", result["changed"])


class CodeChanges(MadeUpRepo):
    def changed(self, files=None, **kw):
        self.pull_request(7, files, **kw)
        return self.review(7)["changed"]

    def test_a_changed_workflow_is_listed(self):
        self.assertEqual(self.changed({".github/workflows/check.yml": b"name: check\n# run: echo ok\n"}),
                         [".github/workflows/check.yml: changed"])

    def test_a_removed_workflow_and_an_added_one_are_listed(self):
        self.assertEqual(sorted(self.changed({".github/workflows/extra.yml": b"name: extra\n"},
                                             remove=[".github/workflows/check.yml"])),
                         [".github/workflows/check.yml: removed", ".github/workflows/extra.yml: added"])

    def test_changes_to_any_tool_the_build_script_or_a_test_are_listed(self):
        self.assertEqual(sorted(self.changed({"tools/scripts/gen_stats.py": b"import os\n", "build.py": b"import os\n",
                                              "tests/test_x.py": b"x = 2\n", "tools/new_tool.py": b"y = 1\n"})),
                         ["build.py: changed", "tests/test_x.py: changed", "tools/new_tool.py: added",
                          "tools/scripts/gen_stats.py: changed"])

    def test_changes_to_docs_and_patches_are_not_code_changes(self):
        self.assertEqual(self.changed({"docs/notes.md": b"x\n", "patches/a.patch": b"x\n", "src/lua/mod.lua": b"x\n"}), [])

    def test_the_default_pinned_list_covers_checks_tests_tools_and_build(self):
        self.assertEqual(sorted(rp.PINNED), [".github", "build.py", "tests", "tools"])
        self.assertEqual(rp.RULES, ("files", "privacy", "patches"))

    def test_a_pinned_path_that_does_not_exist_is_not_passed_over_in_silence(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"})
        changed = self.review(7, pinned=(".github", "no/such/path"))["changed"]
        self.assertEqual(len(changed), 1)
        self.assertIn("nothing by that name", changed[0])


class WhoseIsIt(MadeUpRepo):
    def test_a_pull_request_with_no_branch_on_the_remote_is_a_strangers(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"})
        self.assertFalse(self.review(7)["own"])

    def test_a_pull_request_from_a_branch_of_the_repository_is_ours(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"}, own=True)
        self.assertTrue(self.review(7)["own"])

    def test_a_branch_that_has_moved_on_does_not_make_an_older_commit_ours(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"}, own=True)
        git(self.repo, "branch", "-q", "-f", "work-7", self.base)
        self.assertFalse(self.review(7)["own"])


class Refusals(MadeUpRepo):
    def test_a_pull_request_that_does_not_exist_is_an_error(self):
        with self.assertRaises(rp.ReviewError):
            self.review(99)

    def test_a_stale_ref_left_from_before_is_never_judged(self):
        # leftovers under the very names the tool uses, pointing at something harmless
        self.pull_request(7, {"docs/notes.md": b"fine\n"})
        merge = git(self.repo, "rev-parse", "refs/pull/7/merge")
        git(self.repo, "update-ref", "refs/review/pr-8-merge", merge)
        git(self.repo, "update-ref", "refs/review/pr-8-head", git(self.repo, "rev-parse", "refs/pull/7/head"))
        with self.assertRaises(rp.ReviewError):
            self.review(8)

    def test_a_preview_of_an_older_push_is_refused(self):
        self.pull_request(7, {"docs/notes.md": b"fine\n"})
        # the pull request moves on to a commit with a game file; the preview is still the old one
        git(self.repo, "checkout", "-q", "-b", "later", "refs/pull/7/head")
        write(self.repo, {"vanilla/game.txt": b"game\n"})
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "later push")
        git(self.repo, "update-ref", "refs/pull/7/head", "HEAD")
        git(self.repo, "checkout", "-q", "-f", "main")
        git(self.repo, "branch", "-q", "-D", "later")
        with self.assertRaises(rp.ReviewError) as caught:
            self.review(7)
        self.assertIn("merge preview is of", str(caught.exception))

    def test_a_pull_request_with_no_preview_is_refused(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"}, preview=False)
        with self.assertRaises(rp.ReviewError):
            self.review(7)

    def test_something_that_is_not_a_merge_preview_is_refused(self):
        git(self.repo, "update-ref", "refs/pull/5/merge", self.base)   # a plain commit, one parent
        git(self.repo, "update-ref", "refs/pull/5/head", self.base)
        with self.assertRaises(rp.ReviewError):
            self.review(5)

    def test_a_number_that_is_not_a_number_is_refused(self):
        for bad in ("7; rm -rf x", "--upload-pack=x", "", "1/../2", "٧", None, 7.0):
            with self.assertRaises(rp.ReviewError, msg=repr(bad)):
                self.review(bad)

    def test_a_checkout_that_is_not_at_the_merge_target_is_refused(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"})
        write(self.repo, {"docs/local.md": b"a commit main on GitHub does not have\n"})
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "local only")
        with self.assertRaises(rp.ReviewError) as caught:
            self.review(7)
        self.assertIn("would merge into", str(caught.exception))

    def test_a_checkout_with_an_edited_checker_is_refused(self):
        self.pull_request(7, {"docs/notes.md": b"x\n"})
        write(self.repo, {"tools/scripts/check_repo.py": b"print('edited locally, not committed')\n"})
        with self.assertRaises(rp.ReviewError) as caught:
            self.review(7)
        self.assertIn("uncommitted changes", str(caught.exception))

    def test_refs_are_removed_again_whatever_happens(self):
        self.pull_request(7, {"vanilla/x.as": b"game code\n"})
        self.review(7)
        with self.assertRaises(rp.ReviewError):
            self.review(99)
        self.assertEqual(git(self.repo, "for-each-ref", "refs/review"), "")

    def test_the_checkout_itself_is_not_touched(self):
        self.pull_request(7, {"docs/notes.md": b"changed by the pull request\n"})
        self.review(7)
        with open(os.path.join(self.repo, "docs", "notes.md"), "rb") as f:
            self.assertEqual(f.read(), b"notes\n")
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "main")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "FETCH_HEAD")))


class CommandLine(MadeUpRepo):
    """main(): the words and the exit code a maintainer acts on."""

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rp.main(list(argv), repo=self.repo, remote=".")
        return code, out.getvalue()

    def run_review(self, number):
        # main() calls review() with the default rules, patches included. A made-up repository has
        # no patches, so route it to the two rules it can satisfy.
        real = rp.review
        rp.review = lambda repo, n, remote="origin": real(repo, n, remote=remote, rules=RULES)
        try:
            return self.run_main(str(number))
        finally:
            rp.review = real

    def test_nothing_found_is_exit_0_and_gives_the_exact_merge_command(self):
        head = self.pull_request(7, {"docs/notes.md": b"x\n"})
        code, out = self.run_review(7)
        self.assertEqual(code, 0, out)
        self.assertIn("Nothing found", out)
        self.assertIn(f"gh pr merge 7 --squash --match-head-commit {head}", out)
        self.assertIn("a stranger's pull request", out)

    def test_a_problem_is_exit_1(self):
        self.pull_request(7, {"vanilla/x.as": b"game code\n"})
        code, out = self.run_review(7)
        self.assertEqual(code, 1, out)
        self.assertIn("NOT OK to merge", out)
        self.assertNotIn("Nothing found", out)

    def test_code_changed_by_a_stranger_is_exit_1(self):
        self.pull_request(7, {"build.py": b"import os\n"})
        code, out = self.run_review(7)
        self.assertEqual(code, 1, out)
        self.assertIn("[code changed] build.py: changed", out)
        self.assertIn("NOT OK to merge", out)

    def test_code_changed_on_our_own_branch_is_listed_and_exit_0(self):
        self.pull_request(7, {"build.py": b"import os\n"}, own=True)
        code, out = self.run_review(7)
        self.assertEqual(code, 0, out)
        self.assertIn("[code changed] build.py: changed", out)
        self.assertIn("a branch of this repository", out)
        self.assertIn("read those changes", out)

    def test_a_change_to_the_mods_own_code_is_listed_and_said_to_be_code(self):
        self.pull_request(7, {"src/ours/list/job.as": b"function XsA()\n{\n}\n"})
        code, out = self.run_review(7)
        self.assertEqual(code, 0, out)
        self.assertIn("[mod code] src/ours/list/job.as: added", out)
        self.assertIn("BEFORE you run the tests", out)

    def test_a_pull_request_that_leaves_the_mods_code_alone_gets_no_such_line(self):
        self.pull_request(7, {"README.md": b"# readme\n\nmore\n"})
        code, out = self.run_review(7)
        self.assertEqual(code, 0, out)
        self.assertNotIn("[mod code]", out)
        self.assertNotIn("BEFORE you run the tests", out)

    def test_our_own_branch_with_a_game_file_is_still_exit_1(self):
        self.pull_request(7, {"vanilla/x.as": b"game code\n"}, own=True)
        self.assertEqual(self.run_review(7)[0], 1)

    def test_could_not_check_is_exit_2_and_says_not_checked(self):
        code, out = self.run_review(99)
        self.assertEqual(code, 2, out)
        self.assertIn("NOT CHECKED", out)
        self.assertNotIn("Nothing found", out)

    def test_wrong_use_is_exit_2(self):
        for argv in ([], ["7", "8"], ["--own"], ["--help"]):
            self.assertEqual(self.run_main(*argv)[0], 2, argv)

    def test_there_is_no_switch_to_wave_code_changes_through(self):
        self.pull_request(7, {"build.py": b"import os\n"})
        self.assertEqual(self.run_main("7", "--own")[0], 2)


if __name__ == "__main__":
    unittest.main()
