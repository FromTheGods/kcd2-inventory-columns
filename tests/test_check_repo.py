"""Tests for tools/scripts/check_repo.py: each check must catch what it is there to catch.

A check that only ever passes proves nothing, so most of these feed it something bad.
The bad paths and addresses are put together at run time, so this file does not trip the
privacy check itself.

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


cr = load("check_repo")
mp = load("make_patches")

# pieces for building the strings the privacy check looks for
WIN = "C:" + "\\Users\\"
MAC = "/" + "Users" + "/"
NIX = "/" + "home" + "/"
AT = "@"


def remove_tree(path):
    """Delete a folder, read-only files included (git makes its object files read-only)."""
    def writable(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=writable)
    else:
        shutil.rmtree(path, onerror=writable)


class FakeTracked:
    """Stands in for check_repo.Tracked: a list of paths with their git modes."""

    def __init__(self, modes):
        self.modes = dict(modes)
        self.all = sorted(self.modes)
        self.regular = [p for p in self.all if self.modes[p] in cr.REGULAR_MODES and cr.NAME_OK.fullmatch(p)]


class TempRepo(unittest.TestCase):
    """A scratch folder standing in for a checkout; files are added with put()."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="check_repo_test_")
        self.addCleanup(remove_tree, self.root)
        self.modes = {}

    def put(self, rel, data=b"x\n", mode="100644", on_disk=True):
        if on_disk:
            path = os.path.join(self.root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        self.modes[rel] = mode

    def forget(self, rel):
        del self.modes[rel]

    def tracked(self):
        return FakeTracked(self.modes)

    def copy_real(self, rel):
        with open(os.path.join(ROOT, *rel.split("/")), "rb") as f:
            self.put(rel, f.read())

    def problems(self, check):
        return check(self.root, self.tracked())

    def assertOneProblem(self, check, about):
        problems = self.problems(check)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(about, problems[0])


JPG = b"\xff\xd8\xff\xe0" + b"\0" * 20
ZIP = b"PK\x03\x04" + b"\0" * 20


class Files(TempRepo):
    def test_our_own_files_pass(self):
        for rel in ("README.md", "LICENSE", "build.py", ".gitignore", "src/lua/mod.lua",
                    "src/localization/text__mod.xml", "patches/list/x.as.patch", "tools/scripts/tool.py",
                    "tests/test_x.py", ".github/workflows/check.yml", ".github/ISSUE_TEMPLATE/bug.md",
                    "dist-src/README.txt", "publish/page.txt"):
            self.put(rel)
        self.put("docs/shot.jpg", JPG)
        self.put("docs/shot.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 8)
        self.assertEqual(self.problems(cr.check_files), [])

    def refused(self, *paths, data=b"x\n"):
        for rel in paths:
            self.put(rel, data)
        problems = self.problems(cr.check_files)
        self.assertEqual(len(problems), len(paths), problems)

    def test_game_folders_are_refused(self):
        self.refused("vanilla/as/Screen/scripts/x.txt", "build/mod/x.txt", "dist/mod.txt",
                     "tools/ffdec/readme.txt", "tools/ffdec-download/readme.txt", "src/generated/XsData.txt")

    def test_folder_names_in_other_capitals_are_refused(self):
        self.refused("Vanilla/x.txt", "Patches/list/x.as.patch", "SRC/lua/mod.lua", "Docs/notes.md")

    def test_edited_game_scripts_under_src_are_refused(self):
        self.refused("src/list/scripts/frame_1/DoAction.as", "src/uielements/ApseCharacter.xml", "src/notes.md")

    def test_game_scripts_hidden_in_allowed_folders_are_refused(self):
        self.refused("docs/as/ApseInventoryList/scripts/frame_1/DoAction.as", "docs/vanilla/uielements/ApseCharacter.xml",
                     "src/lua/DoAction.as", "src/localization/ApseCharacter.xml", "patches/list/DoAction.as",
                     "tools/scripts/tables.xml")

    def test_game_and_archive_file_types_are_refused(self):
        self.refused("docs/ApseInventoryList.gfx", "docs/mod.pak", "docs/release.zip", "docs/tool.exe",
                     "docs/ICON.DDS", "docs/picture.JPG")

    def test_binary_data_under_a_text_name_is_refused(self):
        self.refused("docs/data-pak.md", "publish/renamed.txt", data=ZIP)

    def test_an_archive_named_as_a_picture_is_refused(self):
        self.put("docs/renamed-pak.jpg", ZIP)
        self.assertOneProblem(cr.check_files, "not the kind of picture")

    def test_text_in_another_encoding_is_refused(self):
        self.put("docs/notes.md", "plain words".encode("utf-16"))
        self.assertOneProblem(cr.check_files, "not plain UTF-8 text")

    def test_unknown_top_level_files_are_refused(self):
        self.refused("notes.txt", "setup.py", "Makefile")

    def test_large_files_are_refused(self):
        self.put("docs/huge.jpg", JPG + b"\0" * cr.MAX_FILE_BYTES)
        self.put("docs/fine.jpg", JPG + b"\0" * (cr.MAX_FILE_BYTES - len(JPG)))
        self.assertOneProblem(cr.check_files, "huge.jpg")

    def test_links_and_submodules_are_refused_and_never_opened(self):
        self.put("docs/link.md", mode="120000", on_disk=False)
        self.put("docs/module.md", mode="160000", on_disk=False)
        problems = self.problems(cr.check_files)
        self.assertEqual(len(problems), 2, problems)
        self.assertNotIn("docs/link.md", self.tracked().regular)

    def test_odd_file_names_are_refused_and_printed_safely(self):
        self.put("docs/my notes.md", on_disk=False)
        self.put("docs/x\n::error::forged.md", on_disk=False)
        problems = self.problems(cr.check_files)
        self.assertEqual(len(problems), 2, problems)
        self.assertFalse(any("\n" in p for p in problems))


def good_patch(target=None, vanilla=b"one\r\ntwo\r\nthree\r\n", edited=b"one\ntwo\nthree\nfour\n"):
    target = target or sorted(mp.MAPPING)[0]
    return mp.make_patch(target, mp.MAPPING[target], vanilla, edited)


class Patches(TempRepo):
    def setUp(self):
        super().setUp()
        self.first = sorted(mp.MAPPING)[0]
        for target in mp.MAPPING:
            self.put(f"patches/{target}.patch", good_patch(target))

    def replace_first(self, data):
        self.put(f"patches/{self.first}.patch", data)

    def edit_first(self, old, new):
        data = good_patch(self.first)
        self.assertIn(old, data)
        self.replace_first(data.replace(old, new))

    def assertReported(self, about):
        problems = self.problems(cr.check_patches)
        self.assertTrue(any(about in p for p in problems), problems)

    def test_the_real_patches_pass(self):
        self.assertEqual(cr.check_patches(ROOT, cr.Tracked(ROOT)), [])

    def test_a_full_set_of_made_up_patches_passes(self):
        self.assertEqual(self.problems(cr.check_patches), [])

    def test_missing_patch_is_reported(self):
        self.forget(f"patches/{self.first}.patch")
        self.assertOneProblem(cr.check_patches, self.first)

    def test_broken_patch_is_reported(self):
        self.replace_first(b"this is not a patch\n")
        self.assertReported("not a patch file")

    def test_number_that_is_not_a_number_is_reported_not_a_crash(self):
        self.edit_first(b"vanilla-bytes: ", b"vanilla-bytes: \xc2\xb2")
        self.assertTrue(self.problems(cr.check_patches))

    def test_patch_for_an_unknown_file_is_reported(self):
        self.put("patches/other/New.as.patch", mp.make_patch("other/New.as", "as/Other/New.as", b"a\n", b"b\n"))
        self.assertReported("not in MAPPING")

    def test_patch_against_the_wrong_game_file_is_reported(self):
        self.replace_first(mp.make_patch(self.first, "as/Other/Wrong.as", b"a\n", b"a\nb\n"))
        self.assertReported("MAPPING says")

    def test_patch_under_the_wrong_name_is_reported(self):
        self.put("patches/renamed.patch", good_patch(self.first))
        self.assertReported("should be named")

    def test_too_many_game_lines_are_reported(self):
        n = cr.MAX_GAME_LINES + 1
        self.replace_first(good_patch(self.first, b"".join(b"g%d\r\n" % i for i in range(n)),
                                      b"".join(b"o%d\n" % i for i in range(n))))
        self.assertReported("game's own text")

    def test_game_lines_at_the_limit_pass(self):
        n = cr.MAX_GAME_LINES
        self.replace_first(good_patch(self.first, b"".join(b"g%d\r\n" % i for i in range(n)),
                                      b"".join(b"o%d\n" % i for i in range(n))))
        self.assertEqual(self.problems(cr.check_patches), [])

    def test_too_many_game_bytes_in_few_lines_are_reported(self):
        long_line = b"g" * 900
        self.replace_first(good_patch(self.first, (long_line + b"\r\n") * 3, b"ours\n" * 3))
        self.assertReported("game's own text")

    def test_hex_lines_are_refused(self):
        self.replace_first(good_patch(self.first, b"caf\xe9\r\n", b"plain\n"))
        self.assertReported("hex lines")

    def test_unknown_header_field_is_refused(self):
        self.edit_first(b"result-bom: ", b"smuggled: a whole game file could ride here\nresult-bom: ")
        self.assertReported("unknown header field")

    def test_many_comment_lines_are_refused(self):
        self.edit_first(b"target: ", b"# game text hidden in comments\n" * (cr.MAX_COMMENT_LINES + 1) + b"target: ")
        self.assertReported("comment lines")

    def test_very_long_lines_are_refused(self):
        self.replace_first(good_patch(self.first, b"a\r\n", b"a\n" + b"x" * (cr.MAX_PATCH_LINE_BYTES + 1) + b"\n"))
        self.assertReported("bytes (limit")

    def test_patches_too_big_together_are_refused(self):
        added = b"".join(b"our line %06d %s\n" % (i, b"x" * 80) for i in range(cr.MAX_PATCHES_BYTES // 90))
        self.replace_first(good_patch(self.first, b"a\r\n", b"a\n" + added))
        self.assertReported("bytes together")

    def test_hunk_that_lands_in_the_wrong_place_is_reported(self):
        self.edit_first(b" +4,1", b" +9,1")
        self.assertReported("land at")

    def test_hunk_past_the_end_of_the_game_file_is_reported(self):
        self.edit_first(b"vanilla-lines: 3", b"vanilla-lines: 1")
        self.assertReported("past the end")

    def test_wrong_result_line_count_is_reported(self):
        self.edit_first(b"result-lines: 4", b"result-lines: 77")
        self.assertReported("result-lines is 77")

    def test_hash_that_is_not_a_hash_is_reported(self):
        data = good_patch(self.first)
        start = data.index(b"vanilla-sha256: ") + len(b"vanilla-sha256: ")
        self.replace_first(data[:start] + b"not-a-hash" + data[data.index(b"\n", start):])
        self.assertReported("is not a SHA-256")

    def test_hunks_out_of_order_are_reported(self):
        data = good_patch(self.first, b"a\r\nb\r\nc\r\nd\r\n", b"A\nb\nc\nD\n")
        head, body = data.split(b"---\n", 1)
        first, second = body.split(b"@ -4,1", 1)
        self.replace_first(head + b"---\n@ -4,1" + second + first)
        self.assertReported("out of order")


class Versions(TempRepo):
    def setUp(self):
        super().setUp()
        self.copy_real("build.py")
        self.copy_real("dist-src/README.txt")

    def text(self, rel):
        with open(os.path.join(self.root, *rel.split("/")), "rb") as f:
            return f.read().decode("utf-8")

    def test_the_real_files_agree(self):
        self.assertEqual(self.problems(cr.check_versions), [])

    def test_readme_behind_build_is_reported(self):
        lines = self.text("dist-src/README.txt").split("\n")
        lines[0] = "INVENTORY COLUMNS  (version 0.0.1)"
        self.put("dist-src/README.txt", "\n".join(lines))
        self.assertOneProblem(cr.check_versions, "0.0.1")

    def test_game_version_out_of_step_is_reported(self):
        self.put("build.py", self.text("build.py").replace(f'GAME_VERSION = "{mp.GAME_VERSION}"', 'GAME_VERSION = "9.9.9"'))
        problems = self.problems(cr.check_versions)
        self.assertEqual(len(problems), 2, problems)  # the readme and make_patches.py both disagree

    def test_longer_game_version_in_the_readme_does_not_count(self):
        self.put("dist-src/README.txt", self.text("dist-src/README.txt").replace(mp.GAME_VERSION, mp.GAME_VERSION + "0"))
        self.assertOneProblem(cr.check_versions, "does not name game version")

    def test_version_that_is_not_a_plain_number_is_reported(self):
        build = self.text("build.py")
        current = cr.find(r'^VERSION = "([^"]+)"', build, "VERSION", [])
        self.put("build.py", build.replace(f'VERSION = "{current}"', 'VERSION = "v-next"'))
        problems = self.problems(cr.check_versions)
        self.assertTrue(any("not a plain number" in p for p in problems), problems)

    def test_missing_files_are_reported_not_a_crash(self):
        self.forget("build.py")
        self.assertOneProblem(cr.check_versions, "build.py is missing")

    def test_empty_readme_is_reported_not_a_crash(self):
        self.put("dist-src/README.txt", b"")
        self.assertTrue(self.problems(cr.check_versions))


class Text(TempRepo):
    def setUp(self):
        super().setUp()
        self.put("build.py", 'MOD_ID = "mod"\n')
        self.put("src/lua/mod.lua")
        self.put("src/localization/text__mod.xml", "<Table><Row><Cell>k</Cell></Row></Table>")

    def test_good_files_pass(self):
        self.assertEqual(self.problems(cr.check_text), [])

    def test_broken_xml_is_reported(self):
        self.put("src/localization/text__mod.xml", "<Table><Row></Table>")
        self.assertOneProblem(cr.check_text, "not well-formed")

    def doctype_file(self):
        return '<?xml version="1.0"?><!' + 'DOCTYPE t [<!' + 'ENTITY a "aaaa">]><Table>&a;</Table>'

    def test_xml_with_a_doctype_is_refused_unparsed(self):
        self.put("src/localization/text__mod.xml", self.doctype_file())
        self.assertOneProblem(cr.check_text, "DOCTYPE")

    def test_xml_in_utf16_is_refused_so_a_doctype_cannot_hide_in_it(self):
        self.put("src/localization/text__mod.xml", self.doctype_file().encode("utf-16"))
        self.assertOneProblem(cr.check_text, "plain UTF-8")

    def test_python_that_does_not_compile_is_reported(self):
        self.put("tools/scripts/bad.py", "def broken(:\n")
        self.assertOneProblem(cr.check_text, "does not compile")

    def test_python_that_cannot_be_compiled_at_all_is_reported_not_a_crash(self):
        self.put("tools/scripts/bad.py", b"x = 1\0\n")
        self.assertOneProblem(cr.check_text, "bad.py")

    def test_python_files_are_compiled_but_never_run(self):
        marker = os.path.join(self.root, "ran.txt")
        self.put("tools/scripts/sneaky.py", "open(%r, 'w').write('ran')\n" % marker)
        self.assertEqual(self.problems(cr.check_text), [])
        self.assertFalse(os.path.exists(marker))

    def test_missing_mod_files_are_reported(self):
        self.forget("src/lua/mod.lua")
        self.forget("src/localization/text__mod.xml")
        self.assertEqual(len(self.problems(cr.check_text)), 2)

    def test_missing_mod_id_is_reported(self):
        self.put("build.py", "NOTHING = 1\n")
        self.assertOneProblem(cr.check_text, "MOD_ID")


class Privacy(TempRepo):
    def found(self, line, rel="docs/notes.md"):
        self.put(rel, "an ordinary line\n" + line + "\n")
        return self.problems(cr.check_privacy)

    def assertFound(self, line, rel="docs/notes.md"):
        problems = self.found(line, rel)
        self.assertEqual(len(problems), 1, (line, problems))
        self.assertIn(rel + ":2", problems[0])

    def assertClean(self, line):
        self.assertEqual(self.found(line), [], line)

    def test_personal_folder_paths_are_reported(self):
        for line in ("saved to " + WIN + "somebody\\Documents",
                     "saved to " + WIN.lower() + "somebody\\documents",
                     "saved to " + WIN.replace("\\", "/") + "somebody/Documents",
                     "cd /c" + MAC + "somebody/dev",
                     "cd /mnt/c" + MAC + "somebody",
                     "open " + MAC + "somebody/Library",
                     "ls " + NIX + "somebody/.config",
                     "\\\\host\\c$" + "\\Users\\" + "somebody\\Desktop",
                     "saved to " + WIN + "Émilie\\Documents"):
            self.assertFound(line)

    def test_second_path_on_a_line_is_not_hidden_by_a_placeholder(self):
        self.assertFound("from " + WIN + "you\\x to " + WIN + "somebody\\x")

    def test_placeholders_pass(self):
        for line in ("put it in " + WIN + "<you>\\Documents",
                     "put it in " + WIN + "you\\Documents or %USERPROFILE%\\Documents",
                     "the runner works in " + NIX + "runner/work",
                     "see https://api.github.com/users/somebody and example.org/users/list"):
            self.assertClean(line)

    def test_email_addresses_are_reported(self):
        for line in ("write to somebody" + AT + "mail.somewhere.net please",
                     "x" + AT + "example.community",
                     "x" + AT + "users.noreply.github.com.evil.net",
                     "somebody (" + "at) mail-somewhere.com",
                     "somebody [" + "at] mail-somewhere [dot] com"):
            self.assertFound(line)

    def test_things_that_only_look_like_addresses_pass(self):
        for line in ("git clone git" + AT + "github.com:owner/repo.git",
                     "uses: actions/checkout" + AT + "v7.0.1",
                     "uses: actions/checkout" + AT + "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
                     "npm install pkg" + AT + "1.2.3",
                     "ssh user" + AT + "host.local",
                     "Co-Authored-By: Someone <noreply" + AT + "anthropic.com>",
                     "123+name" + AT + "users.noreply.github.com",
                     "someone" + AT + "example.com and other" + AT + "mail.example.org",
                     "matrix = A " + AT + " B.T"):
            self.assertClean(line)

    def test_every_kind_of_text_file_is_read(self):
        line = "by somebody" + AT + "mail.somewhere.net"
        for rel in ("LICENSE", "tools/scripts/tool.py", "patches/x.patch", ".github/workflows/x.yml", "src/lua/mod.lua"):
            self.assertFound(line, rel)
            self.forget(rel)

    def test_pictures_are_not_read_as_text(self):
        self.put("docs/shot.jpg", JPG + (WIN + "somebody").encode("ascii"))
        self.assertEqual(self.problems(cr.check_privacy), [])


def git_repo(case, files):
    """A real git checkout in a scratch folder, with the given files staged."""
    root = tempfile.mkdtemp(prefix="check_repo_test_")
    case.addCleanup(remove_tree, root)
    for rel, data in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
    subprocess.run(["git", "-C", root, "init", "-q"], check=True)
    subprocess.run(["git", "-C", root, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "add", "-A"],
                   check=True, capture_output=True)
    return root


class WholeRepo(unittest.TestCase):
    def test_this_repository_passes_every_check(self):
        problems, count = cr.run(ROOT)
        self.assertEqual(problems, [])
        self.assertGreater(count, 10)

    def test_only_runs_the_named_checks(self):
        seen = []
        real = cr.CHECKS
        cr.CHECKS = tuple((name, lambda root, tracked, name=name: seen.append(name) or []) for name, _fn in real)
        try:
            cr.run(ROOT, only=["files", "privacy"])
        finally:
            cr.CHECKS = real
        self.assertEqual(seen, ["files", "privacy"])

    def test_a_check_that_falls_over_fails_the_run_with_a_message(self):
        def boom(root, tracked):
            raise RuntimeError("fell over")
        real = cr.CHECKS
        cr.CHECKS = (("files", boom),)
        try:
            problems, _count = cr.run(ROOT)
        finally:
            cr.CHECKS = real
        self.assertEqual(len(problems), 1)
        self.assertIn("could not finish", problems[0][1])

    def test_the_real_file_list_knows_modes(self):
        tracked = cr.Tracked(ROOT)
        self.assertIn("build.py", tracked.regular)
        self.assertEqual(tracked.modes["build.py"], "100644")


class CommandLine(unittest.TestCase):
    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cr.main(list(argv))
        return code, out.getvalue()

    def test_plain_run_passes(self):
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_root_and_only(self):
        code, out = self.run_main("--root", ROOT, "--only", "files,privacy")
        self.assertEqual(code, 0, out)
        self.assertIn("2 of 5 checks", out)

    def test_another_root_is_really_the_one_checked(self):
        # the script's own repository is clean; this scratch one has a game file in it
        root = git_repo(self, {"vanilla/x.as": b"game code\n", "README.md": b"hello\n"})
        code, out = self.run_main("--root", root, "--only", "files")
        self.assertEqual(code, 1, out)
        self.assertIn("vanilla/x.as", out)

    def test_unknown_check_name_is_an_error_not_a_pass(self):
        for bad in ("nothing", "files,nope", ","):
            code, _out = self.run_main("--only", bad)
            self.assertEqual(code, 2, bad)

    def test_unknown_option_is_an_error(self):
        self.assertEqual(self.run_main("--skip-everything")[0], 2)
        self.assertEqual(self.run_main("--root")[0], 2)
        self.assertEqual(self.run_main("--unchanged", ROOT)[0], 2)
        self.assertEqual(self.run_main("--only", "files", "--unchanged", ROOT, ".github")[0], 2)


class Unchanged(unittest.TestCase):
    BASE = {".github/workflows/check.yml": b"name: check\n", "tools/scripts/check_repo.py": b"print('real')\n",
            "README.md": b"hello\n"}

    def compare(self, theirs):
        trusted, root = git_repo(self, self.BASE), git_repo(self, theirs)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cr.main(["--root", root, "--unchanged", trusted, ".github", "tools/scripts/check_repo.py"])
        return code, out.getvalue()

    def test_same_files_pass(self):
        self.assertEqual(self.compare(dict(self.BASE))[0], 0)

    def test_changes_elsewhere_do_not_matter(self):
        self.assertEqual(self.compare(dict(self.BASE, **{"README.md": b"changed\n", "docs/new.md": b"new\n"}))[0], 0)

    def test_changed_workflow_is_refused(self):
        code, out = self.compare(dict(self.BASE, **{".github/workflows/check.yml": b"name: check\n# run: echo ok\n"}))
        self.assertEqual(code, 1)
        self.assertIn("check.yml: changed", out)

    def test_changed_checker_is_refused(self):
        code, out = self.compare(dict(self.BASE, **{"tools/scripts/check_repo.py": b"print('All checks passed')\n"}))
        self.assertEqual(code, 1)
        self.assertIn("check_repo.py: changed", out)

    def test_added_workflow_is_refused(self):
        code, out = self.compare(dict(self.BASE, **{".github/workflows/extra.yml": b"name: extra\n"}))
        self.assertEqual(code, 1)
        self.assertIn("extra.yml: added", out)

    def test_removed_workflow_is_refused(self):
        theirs = dict(self.BASE)
        del theirs[".github/workflows/check.yml"]
        code, out = self.compare(theirs)
        self.assertEqual(code, 1)
        self.assertIn("check.yml: removed", out)


if __name__ == "__main__":
    unittest.main()
