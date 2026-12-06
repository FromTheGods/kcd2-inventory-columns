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


class TempRepo(unittest.TestCase):
    """A scratch folder standing in for a checkout; files are added with put()."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="check_repo_test_")
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.files = []

    def put(self, rel, data=b"x\n"):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        if rel not in self.files:
            self.files.append(rel)

    def copy_real(self, rel):
        with open(os.path.join(ROOT, *rel.split("/")), "rb") as f:
            self.put(rel, f.read())


class Files(TempRepo):
    def test_our_own_files_pass(self):
        for rel in ("README.md", "build.py", "src/lua/mod.lua", "src/localization/text__mod.xml",
                    "patches/list/x.as.patch", "docs/shot.jpg", "tools/scripts/tool.py"):
            self.put(rel)
        self.assertEqual(cr.check_files(self.root, self.files), [])

    def test_game_folders_are_refused(self):
        for rel in ("vanilla/as/Screen/scripts/x.as", "build/mod/x.txt", "dist/mod.txt",
                    "tools/ffdec/readme.txt", "src/generated/XsData.snippet"):
            self.put(rel)
        problems = cr.check_files(self.root, self.files)
        self.assertEqual(len(problems), len(self.files), problems)

    def test_edited_game_scripts_under_src_are_refused(self):
        self.put("src/list/scripts/frame_1/DoAction.as")
        self.put("src/uielements/ApseCharacter.xml")
        self.assertEqual(len(cr.check_files(self.root, self.files)), 2)

    def test_game_and_archive_file_types_are_refused(self):
        for rel in ("docs/ApseInventoryList.gfx", "docs/mod.pak", "docs/release.zip", "docs/tool.exe", "docs/ICON.DDS"):
            self.put(rel)
        self.assertEqual(len(cr.check_files(self.root, self.files)), len(self.files))

    def test_large_files_are_refused(self):
        self.put("docs/huge.jpg", b"\0" * (cr.MAX_FILE_BYTES + 1))
        self.put("docs/fine.jpg", b"\0" * cr.MAX_FILE_BYTES)
        problems = cr.check_files(self.root, self.files)
        self.assertEqual(len(problems), 1)
        self.assertIn("huge.jpg", problems[0])


class Patches(TempRepo):
    def add_all_patches(self, vanilla=b"one\r\ntwo\r\nthree\r\n", edited=b"one\ntwo\nthree\nfour\n"):
        for target, vanilla_rel in mp.MAPPING.items():
            self.put(f"patches/{target}.patch", mp.make_patch(target, vanilla_rel, vanilla, edited))

    def test_the_real_patches_pass(self):
        files = cr.tracked(ROOT)
        self.assertEqual(cr.check_patches(ROOT, files), [])

    def test_a_full_set_of_made_up_patches_passes(self):
        self.add_all_patches()
        self.assertEqual(cr.check_patches(self.root, self.files), [])

    def test_missing_patch_is_reported(self):
        self.add_all_patches()
        gone = self.files.pop()
        problems = cr.check_patches(self.root, self.files)
        self.assertEqual(len(problems), 1)
        self.assertIn(gone, problems[0])

    def test_broken_patch_is_reported(self):
        self.add_all_patches()
        self.put(self.files[0], b"this is not a patch\n")
        problems = cr.check_patches(self.root, self.files)
        self.assertTrue(any("not a patch file" in p for p in problems), problems)

    def test_patch_for_an_unknown_file_is_reported(self):
        self.add_all_patches()
        self.put("patches/other/New.as.patch", mp.make_patch("other/New.as", "as/Other/New.as", b"a\n", b"b\n"))
        problems = cr.check_patches(self.root, self.files)
        self.assertTrue(any("not in MAPPING" in p for p in problems), problems)

    def test_patch_under_the_wrong_name_is_reported(self):
        self.add_all_patches()
        first = sorted(mp.MAPPING)[0]
        self.put("patches/renamed.patch", mp.make_patch(first, mp.MAPPING[first], b"a\n", b"a\nb\n"))
        problems = cr.check_patches(self.root, self.files)
        self.assertTrue(any("should be named" in p for p in problems), problems)

    def test_stray_file_in_patches_is_reported(self):
        self.add_all_patches()
        self.put("patches/notes.txt")
        self.assertEqual(len(cr.check_patches(self.root, self.files)), 1)

    def test_too_much_game_text_is_reported(self):
        many = b"".join(b"game line %d\r\n" % i for i in range(cr.MAX_GAME_LINES + 5))
        replaced = b"".join(b"our line %d\n" % i for i in range(cr.MAX_GAME_LINES + 5))
        self.add_all_patches()
        first = sorted(mp.MAPPING)[0]
        self.put(f"patches/{first}.patch", mp.make_patch(first, mp.MAPPING[first], many, replaced))
        problems = cr.check_patches(self.root, self.files)
        self.assertTrue(any("game's own text" in p for p in problems), problems)


class Versions(TempRepo):
    def setUp(self):
        super().setUp()
        self.copy_real("build.py")
        self.copy_real("dist-src/README.txt")

    def test_the_real_files_agree(self):
        self.assertEqual(cr.check_versions(self.root, self.files), [])

    def test_readme_behind_build_is_reported(self):
        with open(os.path.join(self.root, "dist-src", "README.txt"), "rb") as f:
            lines = f.read().split(b"\n")
        lines[0] = b"INVENTORY COLUMNS  (version 0.0.1)"
        self.put("dist-src/README.txt", b"\n".join(lines))
        problems = cr.check_versions(self.root, self.files)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("0.0.1", problems[0])

    def test_game_version_out_of_step_is_reported(self):
        with open(os.path.join(self.root, "build.py"), "rb") as f:
            build = f.read().decode("utf-8")
        self.put("build.py", build.replace(f'GAME_VERSION = "{mp.GAME_VERSION}"', 'GAME_VERSION = "9.9.9"'))
        problems = cr.check_versions(self.root, self.files)
        self.assertEqual(len(problems), 2, problems)  # the readme and make_patches.py both disagree


class Text(TempRepo):
    def setUp(self):
        super().setUp()
        self.put("build.py", 'MOD_ID = "mod"\n')
        self.put("src/lua/mod.lua")
        self.put("src/localization/text__mod.xml", "<Table><Row><Cell>k</Cell></Row></Table>")

    def test_good_files_pass(self):
        self.assertEqual(cr.check_text(self.root, self.files), [])

    def test_broken_xml_is_reported(self):
        self.put("src/localization/text__mod.xml", "<Table><Row></Table>")
        self.assertEqual(len(cr.check_text(self.root, self.files)), 1)

    def test_xml_with_a_doctype_is_refused_unparsed(self):
        self.put("src/localization/text__mod.xml",
                 '<?xml version="1.0"?><!' + 'DOCTYPE t [<!' + 'ENTITY a "aaaa">]><Table>&a;</Table>')
        problems = cr.check_text(self.root, self.files)
        self.assertEqual(len(problems), 1)
        self.assertIn("DOCTYPE", problems[0])

    def test_python_that_does_not_compile_is_reported(self):
        self.put("tools/scripts/bad.py", "def broken(:\n")
        self.assertEqual(len(cr.check_text(self.root, self.files)), 1)

    def test_missing_mod_files_are_reported(self):
        self.files.remove("src/lua/mod.lua")
        self.files.remove("src/localization/text__mod.xml")
        self.assertEqual(len(cr.check_text(self.root, self.files)), 2)


class Privacy(TempRepo):
    def test_personal_folder_path_is_reported(self):
        self.put("docs/notes.md", "saved to " + "C:" + "\\Users\\" + "somebody\\Documents\n")
        problems = cr.check_privacy(self.root, self.files)
        self.assertEqual(len(problems), 1)
        self.assertIn("docs/notes.md:1", problems[0])

    def test_email_address_is_reported(self):
        self.put("docs/notes.md", "ok line\nwrite to somebody" + "@" + "mail.somewhere.net please\n")
        problems = cr.check_privacy(self.root, self.files)
        self.assertEqual(len(problems), 1)
        self.assertIn("docs/notes.md:2", problems[0])

    def test_placeholders_and_noreply_addresses_pass(self):
        self.put("docs/notes.md",
                 "put it in " + "C:" + "\\Users\\" + "<you>\\Documents or %USERPROFILE%\\Documents\n"
                 "Co-Authored-By: Someone <noreply" + "@" + "anthropic.com>\n"
                 "123+name" + "@" + "users.noreply.github.com\n")
        self.assertEqual(cr.check_privacy(self.root, self.files), [])

    def test_pictures_are_not_read_as_text(self):
        self.put("docs/shot.jpg", ("C:" + "\\Users\\" + "somebody").encode("ascii"))
        self.assertEqual(cr.check_privacy(self.root, self.files), [])


class WholeRepo(unittest.TestCase):
    def test_this_repository_passes_every_check(self):
        problems, count = cr.run(ROOT)
        self.assertEqual(problems, [])
        self.assertGreater(count, 10)

    def test_only_runs_the_named_checks(self):
        seen = []
        real = cr.CHECKS
        cr.CHECKS = tuple((name, lambda root, files, name=name: seen.append(name) or []) for name, _fn in real)
        try:
            cr.run(ROOT, only=["files", "privacy"])
        finally:
            cr.CHECKS = real
        self.assertEqual(seen, ["files", "privacy"])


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
        # a scratch checkout with a game file in it: the script's own repo is clean, this one is not
        root = tempfile.mkdtemp(prefix="check_repo_test_")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        os.makedirs(os.path.join(root, "vanilla"))
        with open(os.path.join(root, "vanilla", "x.as"), "wb") as f:
            f.write(b"game code\n")
        git = ["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t" + "@" + "example.com"]
        subprocess.run(["git", "-C", root, "init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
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


if __name__ == "__main__":
    unittest.main()
