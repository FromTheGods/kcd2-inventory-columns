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

    def __init__(self, modes, root):
        self.modes = dict(modes)
        self.root = root
        self.all = sorted(self.modes)
        self.regular = [p for p in self.all if self.modes[p] in cr.REGULAR_MODES and cr.NAME_OK.fullmatch(p)]

    def read(self, rel):
        return cr.read(self.root, rel)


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
        return FakeTracked(self.modes, self.root)

    def copy_real(self, rel):
        with open(os.path.join(ROOT, *rel.split("/")), "rb") as f:
            self.put(rel, f.read())

    def problems(self, check):
        return check(self.root, self.tracked())

    def assertOneProblem(self, check, about):
        problems = self.problems(check)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(about, problems[0])


JPG_START, JPG_END = b"\xff\xd8\xff\xe0", b"\xff\xd9"
JPG = JPG_START + b"\0" * 20 + JPG_END
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + b"IEND\xaeB`\x82"
XML_REL = "src/localization/text__" + cr.MOD_ID + ".xml"
LUA_REL = "src/lua/" + cr.MOD_ID + ".lua"
ZIP = b"PK\x03\x04" + b"\0" * 20
# our own ActionScript, as it sits under src/ours/: frame code, and members of a game class
OURS_FRAME = ("// what this file is for\nfunction XsThing(a, b)\n{\n   Init();\n   return a;\n}\n"
              "var g_XsTable = {s1:[2]};\nfunction fc_xsCalled()\n{\n}\n")
OURS_MEMBERS = ("   // what these members are for\n   var X0;\n   static var XS_COUNT = 7;\n/*XS_DATA*/\n"
                "   static function XsBuild()\n   {\n      var m = {};\n   }\n   function XsRow(mc)\n   {\n   }\n")
MARKER = b"/*XS_OURS:list/planner.as*/"


class Files(TempRepo):
    def test_our_own_files_pass(self):
        for rel in ("README.md", "LICENSE", "build.py", ".gitignore", LUA_REL, "src/lua/helper.lua",
                    XML_REL, "patches/list/x.as.patch", "tools/scripts/tool.py",
                    "tests/test_x.py", ".github/workflows/check.yml", ".github/ISSUE_TEMPLATE/bug.md",
                    "dist-src/README.txt", "publish/page.txt"):
            self.put(rel)
        self.put("docs/shot.jpg", JPG)
        self.put("docs/shot.png", PNG)
        self.put("docs/anim.gif", b"GIF89a" + b"\0" * 8 + b";")
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.put("src/ours/shared/ItemView.members.as", OURS_MEMBERS)
        self.put("tests/planner/harness.mjs")
        self.put("tests/planner/fixtures/small.txt")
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

    def test_other_file_types_beside_our_scripts_and_tests_are_refused(self):
        self.refused("src/ours/list/planner.txt", "src/ours/notes.md", "src/ours/shared/Tables.xml",
                     "tests/planner/data.json", "tests/planner/run.js", "tests/planner/tool.sh")

    def ours_refused(self, rel, text, count=1):
        self.put(rel, text)
        problems = self.problems(cr.check_files)
        self.assertEqual(len(problems), count, problems)
        self.assertTrue(all(rel in p for p in problems), problems)

    def test_a_game_function_among_ours_is_refused(self):
        self.ours_refused("src/ours/list/planner.as", OURS_FRAME + "function UpdateSortButtons(oldSort, newSort)\n{\n}\n")

    def test_a_loose_statement_among_ours_is_refused(self):
        self.ours_refused("src/ours/list/planner.as", OURS_FRAME + "Init();\n")

    def test_a_game_variable_among_ours_is_refused(self):
        self.ours_refused("src/ours/list/planner.as", "var g_Data;\ng_Mode = 1;\n" + OURS_FRAME, count=2)

    def test_a_game_member_among_ours_is_refused(self):
        self.ours_refused("src/ours/shared/ItemView.members.as",
                          OURS_MEMBERS + "   function ItemView(data)\n   {\n   }\n   var CRITICAL = 3;\n", count=2)

    def test_frame_code_in_a_members_file_is_refused(self):
        self.ours_refused("src/ours/shared/ItemView.members.as", OURS_MEMBERS + "function XsThing()\n{\n}\n", count=3)

    def test_members_in_a_frame_code_file_are_refused(self):
        self.ours_refused("src/ours/list/planner.as", OURS_FRAME + "static var XS_COUNT = 7;\n")

    def test_a_marker_or_data_line_in_the_wrong_file_is_refused(self):
        self.put("src/ours/list/planner.as", OURS_FRAME + "/*XS_OURS:list/job.as*/\n/*XS_DATA*/\n")
        problems = self.problems(cr.check_files)
        self.assertTrue(any("cannot splice another" in p for p in problems), problems)
        self.assertTrue(any("XS_DATA" in p for p in problems), problems)

    def test_a_whole_game_script_among_ours_gives_a_short_report(self):
        self.put("src/ours/list/planner.as", "".join(f"function Game{i}()\n{{\n}}\n" for i in range(40)))
        problems = self.problems(cr.check_files)
        self.assertEqual(len(problems), cr.MAX_FOREIGN_SHOWN + 1, problems)

    def test_the_real_files_of_ours_pass(self):
        top = os.path.join(ROOT, "src", "ours")
        found = 0
        for d, _dirs, names in os.walk(top):
            for n in names:
                self.copy_real(os.path.relpath(os.path.join(d, n), ROOT).replace(os.sep, "/"))
                found += 1
        self.assertGreater(found, 0)
        self.assertEqual(self.problems(cr.check_files), [])

    def test_game_and_archive_file_types_are_refused(self):
        self.refused("docs/ApseInventoryList.gfx", "docs/mod.pak", "docs/release.zip", "docs/tool.exe",
                     "docs/ICON.DDS", "docs/picture.JPG")

    def test_binary_data_under_a_text_name_is_refused(self):
        self.refused("docs/data-pak.md", "publish/renamed.txt", data=ZIP)

    def test_an_archive_named_as_a_picture_is_refused(self):
        self.put("docs/renamed-pak.jpg", ZIP)
        problems = self.problems(cr.check_files)
        self.assertTrue(any("not the kind of picture" in p for p in problems), problems)

    def test_text_in_another_encoding_is_refused(self):
        self.put("docs/notes.md", "plain words".encode("utf-16"))
        self.assertOneProblem(cr.check_files, "not plain UTF-8 text")

    def test_unknown_top_level_files_are_refused(self):
        self.refused("notes.txt", "setup.py", "Makefile")

    def test_large_files_are_refused(self):
        room = cr.MAX_FILE_BYTES - len(JPG_START) - len(JPG_END)
        self.put("docs/huge.jpg", JPG_START + b"\0" * (room + 1) + JPG_END)
        self.put("docs/fine.jpg", JPG_START + b"\0" * room + JPG_END)
        self.assertOneProblem(cr.check_files, "huge.jpg")

    def test_names_that_differ_only_in_capitals_are_refused(self):
        self.put("docs/Notes.md")
        self.put("docs/notes.md", on_disk=False)
        self.put("docs/other.md")
        problems = self.problems(cr.check_files)
        self.assertEqual(len([p for p in problems if "differ only in capitals" in p]), 1, problems)

    def test_gitattributes_is_refused_anywhere(self):
        self.refused(".gitattributes", "docs/.gitattributes", ".github/.gitattributes")

    def test_a_game_text_file_beside_ours_is_refused(self):
        self.refused("src/localization/text__ui_soul.xml", "src/localization/text__" + cr.MOD_ID + "_extra.xml")

    def test_a_picture_with_something_glued_on_is_refused(self):
        self.put("docs/shot.jpg", JPG + ZIP)
        problems = self.problems(cr.check_files)
        self.assertTrue(any("data after its end" in p for p in problems), problems)
        self.assertTrue(any("an archive" in p for p in problems), problems)

    def test_a_picture_with_an_archive_inside_is_refused(self):
        self.put("docs/shot.jpg", JPG_START + ZIP + JPG_END)
        self.assertOneProblem(cr.check_files, "an archive")

    def test_a_picture_with_camera_data_is_refused(self):
        self.put("docs/photo.jpg", JPG_START + b"Exif\0\0GPS" + JPG_END)
        self.put("docs/edited.png", PNG[:8] + b"http://ns.adobe.com/xap/1.0/" + PNG[8:])
        self.assertEqual(len(self.problems(cr.check_files)), 2)

    def test_a_very_long_line_is_refused(self):
        self.put("docs/archive.md", "QUJD" * (cr.MAX_TEXT_LINE // 4 + 1) + "\n")
        self.put("docs/fine.md", "x" * cr.MAX_TEXT_LINE + "\n")
        self.assertOneProblem(cr.check_files, "archive.md")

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

    def add_marker(self, target, marker=MARKER):
        self.put(f"patches/{target}.patch", good_patch(target, edited=b"one\ntwo\n" + marker + b"\nthree\n"))

    def test_a_marker_for_a_tracked_file_of_ours_passes(self):
        self.add_marker(self.first)
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.assertEqual(self.problems(cr.check_patches), [])

    def test_a_marker_for_a_file_that_is_not_tracked_is_reported(self):
        self.add_marker(self.first)
        self.put("src/ours/list/other.as", OURS_FRAME)
        problems = self.problems(cr.check_patches)
        self.assertEqual(len(problems), 2, problems)
        self.assertTrue(any("planner.as, which is not a tracked file" in p for p in problems), problems)
        self.assertTrue(any("other.as: no patch adds a marker" in p for p in problems), problems)

    def test_a_file_of_ours_that_exists_only_on_disk_does_not_count(self):
        self.add_marker(self.first)
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.forget("src/ours/list/planner.as")
        self.assertOneProblem(cr.check_patches, "not a tracked file")

    def main_and_other(self):
        """The main build's targets, and those of the other mod's build."""
        main = sorted(t for t in mp.MAPPING if not t.startswith(mp.OPTIONAL_BASE))
        other = sorted(t for t in mp.MAPPING if t.startswith(mp.OPTIONAL_BASE))
        self.assertGreaterEqual(len(other), 2)
        return main, other

    def test_a_file_of_ours_asked_for_twice_is_reported(self):
        main, _other = self.main_and_other()
        self.add_marker(main[0])
        self.add_marker(main[1])
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.assertOneProblem(cr.check_patches, "asked for 2 times")

    def test_the_other_build_may_ask_for_the_same_file_once_more(self):
        main, other = self.main_and_other()
        self.add_marker(main[0])
        self.add_marker(other[0])
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.assertEqual(self.problems(cr.check_patches), [])
        self.add_marker(other[1])
        self.assertOneProblem(cr.check_patches, "asked for 2 times")

    def test_a_file_only_the_other_build_asks_for_is_never_built_in(self):
        _main, other = self.main_and_other()
        self.add_marker(other[0])
        self.put("src/ours/list/planner.as", OURS_FRAME)
        self.assertOneProblem(cr.check_patches, "no patch adds a marker")

    def test_a_marker_that_points_outside_is_not_a_marker(self):
        for bad in (b"/*XS_OURS:../lua/x.as*/", b"/*XS_OURS:list/planner.txt*/", b"/*XS_OURS:/list/planner.as*/",
                    b"/*XS_OURS:list//planner.as*/", b"x = 1; /*XS_OURS:list/planner.as*/"):
            self.add_marker(self.first, bad)
            self.assertOneProblem(cr.check_patches, "looks like a marker line")

    def test_broken_patch_is_reported(self):
        self.replace_first(b"this is not a patch\n")
        self.assertReported("not a patch file")

    def test_number_that_is_not_a_number_is_reported_not_a_crash(self):
        self.edit_first(b"vanilla-bytes: ", b"vanilla-bytes: \xc2\xb2")
        self.assertTrue(self.problems(cr.check_patches))

    def test_a_missing_patch_is_reported_unless_it_is_still_to_come(self):
        self.assertTrue(set(mp.NOT_YET) <= set(mp.MAPPING))
        for target in mp.MAPPING:
            del self.modes[f"patches/{target}.patch"]
        problems = self.problems(cr.check_patches)
        for target in mp.MAPPING:
            said = any(f"patches/{target}.patch is missing" in p for p in problems)
            self.assertEqual(said, target not in mp.NOT_YET, target)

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

    def test_empty_hunk_is_reported(self):
        self.edit_first(b"@ -4,0 +4,1\n", b"@ -2,0 +2,0\n@ -4,0 +4,1\n")
        self.assertReported("empty hunk")

    def test_eol_exception_outside_the_file_is_reported(self):
        self.edit_first(b"result-eol: lf\n", b"result-eol: lf\neol-except: 90-95 crlf\n")
        self.assertReported("outside the rebuilt file")

    def test_hunks_that_overlap_are_reported(self):
        data = good_patch(self.first, b"a\r\nb\r\nc\r\nd\r\n", b"a\nB\nC\nd\n")
        self.assertIn(b"@ -2,2 +2,2\n-b\n-c\n+B\n+C\n", data)
        self.replace_first(data.replace(b"@ -2,2 +2,2\n-b\n-c\n+B\n+C\n", b"@ -2,2 +2,1\n-b\n-c\n+B\n@ -3,1 +3,1\n-c\n+C\n"))
        self.assertReported("overlaps")

    def test_hex_added_lines_are_refused_too(self):
        self.edit_first(b"\n+four\n", b"\n>" + b"four".hex().encode("ascii") + b"\n")
        self.assertReported("hex lines")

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
        self.put("build.py", 'MOD_ID = "' + cr.MOD_ID + '"\n')
        self.put(LUA_REL)
        self.put(XML_REL, "<Table><Row><Cell>k</Cell></Row></Table>")

    def test_good_files_pass(self):
        self.assertEqual(self.problems(cr.check_text), [])

    def test_broken_xml_is_reported(self):
        self.put(XML_REL, "<Table><Row></Table>")
        self.assertOneProblem(cr.check_text, "not well-formed")

    def doctype_file(self):
        return '<?xml version="1.0"?><!' + 'DOCTYPE t [<!' + 'ENTITY a "aaaa">]><Table>&a;</Table>'

    def test_xml_with_a_doctype_is_refused_unparsed(self):
        self.put(XML_REL, self.doctype_file())
        self.assertOneProblem(cr.check_text, "DOCTYPE")

    def test_xml_in_utf16_is_refused_so_a_doctype_cannot_hide_in_it(self):
        self.put(XML_REL, self.doctype_file().encode("utf-16"))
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
        self.forget(LUA_REL)
        self.forget(XML_REL)
        self.assertEqual(len(self.problems(cr.check_text)), 2)

    def test_another_mod_id_is_reported(self):
        self.put("build.py", 'MOD_ID = "some_other_mod"\n')
        self.assertOneProblem(cr.check_text, "some_other_mod")

    def test_missing_mod_id_is_reported(self):
        self.put("build.py", "NOTHING = 1\n")
        self.assertOneProblem(cr.check_text, "MOD_ID")

    def test_a_picture_in_the_repo_passes(self):
        self.put("publish/images/shot.jpg", JPG)
        self.put("README.md", "![shot](publish/images/shot.jpg)\n")
        self.put("docs/NOTES.md", '![shot](../publish/images/shot.jpg "title")\n')
        self.assertEqual(self.problems(cr.check_text), [])

    def test_a_picture_that_is_not_in_the_repo_is_reported(self):
        self.put("publish/images/new.jpg", JPG)
        self.put("README.md", "![shot](publish/images/old.jpg)\n")
        self.assertOneProblem(cr.check_text, "old.jpg")

    def test_a_picture_on_disk_but_not_tracked_is_reported(self):
        self.put("publish/images/shot.jpg", JPG)
        self.forget("publish/images/shot.jpg")
        self.put("README.md", "![shot](publish/images/shot.jpg)\n")
        self.assertOneProblem(cr.check_text, "shot.jpg")

    def test_web_pictures_and_plain_links_are_left_alone(self):
        self.put("README.md", "![badge](https://example.com/b.svg) [page](missing.md)\n")
        self.assertEqual(self.problems(cr.check_text), [])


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
                     "saved to " + WIN + "Émilie\\Documents",
                     "cd /c" + MAC.lower() + "somebody/dev",
                     "in " + WIN[2:] + "somebody\\AppData",
                     "cp x " + "~" + "somebody/notes",
                     "C:" + "\\Documents and Settings\\" + "somebody\\Desktop"):
            self.assertFound(line)

    def test_second_path_on_a_line_is_not_hidden_by_a_placeholder(self):
        self.assertFound("from " + WIN + "you\\x to " + WIN + "somebody\\x")

    def test_placeholders_pass(self):
        for line in ("put it in " + WIN + "<you>\\Documents",
                     "put it in " + WIN + "you\\Documents or %USERPROFILE%\\Documents",
                     "the runner works in " + NIX + "runner/work",
                     "see https://api.github.com/users/somebody and example.org/users/list",
                     "Steam Deck: " + NIX + "deck/.steam/steam",
                     "see https://www.example.org" + NIX + "index.html",
                     "everyone: " + MAC + "Shared",
                     "put it in " + WIN + "[you]\\Documents",
                     "put it in " + WIN + "your-name\\Documents",
                     "put it in " + WIN + "...\\Documents",
                     "run as " + WIN + "Admin",
                     "takes ~two minutes, see ~/notes"):
            self.assertClean(line)

    def test_email_addresses_are_reported(self):
        for line in ("write to somebody" + AT + "mail.somewhere.net please",
                     "x" + AT + "example.community",
                     "x" + AT + "users.noreply.github.com.evil.net",
                     "somebody (" + "at) mail-somewhere.com",
                     "somebody [" + "at] mail-somewhere [dot] com",
                     "mailto:somebody%" + "40mail.somewhere.net"):
            self.assertFound(line)

    def test_things_that_only_look_like_addresses_pass(self):
        for line in ("git clone git" + AT + "github.com:owner/repo.git",
                     "uses: actions/checkout" + AT + "v7.0.1",
                     "uses: actions/checkout" + AT + "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
                     "npm install pkg" + AT + "1.2.3",
                     "use icon" + AT + "2x.png for sharp screens",
                     "ssh user" + AT + "host.local",
                     "Co-Authored-By: Someone <noreply" + AT + "anthropic.com>",
                     "123+name" + AT + "users.noreply.github.com",
                     "someone" + AT + "example.com and other" + AT + "mail.example.org",
                     "matrix = A " + AT + " B.T"):
            self.assertClean(line)

    def test_every_kind_of_text_file_is_read(self):
        line = "by somebody" + AT + "mail.somewhere.net"
        for rel in ("LICENSE", "tools/scripts/tool.py", "patches/x.patch", ".github/workflows/x.yml", LUA_REL):
            self.assertFound(line, rel)
            self.forget(rel)

    def test_a_huge_line_does_not_stall_the_check(self):
        self.put("docs/long.md", "a" * 200000 + "\n")
        self.assertEqual(self.problems(cr.check_privacy), [])
        self.assertOneProblem(cr.check_files, "long.md")

    def test_pictures_are_not_read_as_text(self):
        self.put("docs/shot.jpg", JPG + (WIN + "somebody").encode("ascii"))
        self.assertEqual(self.problems(cr.check_privacy), [])


def run_git(root, *args, **kw):
    cmd = ["git", "-C", root, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false",
           "-c", "user.name=Test", "-c", "user.email=test" + AT + "example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(cmd + list(args), check=True, capture_output=True, **kw)


def git_repo(case, files, commit=False):
    """A real git checkout in a scratch folder, with the given files staged (and committed)."""
    root = tempfile.mkdtemp(prefix="check_repo_test_")
    case.addCleanup(remove_tree, root)
    subprocess.run(["git", "-C", root, "init", "-q"], check=True)
    write_files(root, files)
    if commit:
        run_git(root, "commit", "-q", "-m", "base", "--allow-empty")
    return root


def write_files(root, files):
    for rel, data in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
    run_git(root, "add", "-A")


def blob(root, data):
    """Store bytes in the repository and return their id, without touching any file."""
    return run_git(root, "hash-object", "-w", "--stdin", input=data).stdout.decode("ascii").strip()


class RealIndex(unittest.TestCase):
    """The file list as git really gives it: modes, links, submodules, nested folders."""

    def setUp(self):
        self.root = git_repo(self, {"README.md": b"hello\n", "docs/notes.md": b"notes\n"})

    def add_entry(self, mode, rel, data=b"docs/notes.md"):
        run_git(self.root, "update-index", "--add", "--cacheinfo", f"{mode},{blob(self.root, data)},{rel}")

    def test_modes_and_content_ids_are_read(self):
        tracked = cr.Tracked(self.root)
        self.assertEqual(tracked.modes["README.md"], "100644")
        self.assertEqual(tracked.blobs["README.md"], blob(self.root, b"hello\n"))
        self.assertEqual(tracked.regular, ["README.md", "docs/notes.md"])

    def test_a_tracked_link_is_listed_but_never_opened(self):
        self.add_entry("120000", "docs/link.md")
        tracked = cr.Tracked(self.root)
        self.assertIn("docs/link.md", tracked.all)
        self.assertNotIn("docs/link.md", tracked.regular)
        problems = cr.check_files(self.root, tracked)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("links and submodules", problems[0])
        self.assertEqual(cr.check_privacy(self.root, tracked), [])

    def test_a_submodule_entry_is_refused(self):
        run_git(self.root, "update-index", "--add", "--cacheinfo", "160000," + "1" * 40 + ",docs/module")
        problems = cr.check_files(self.root, cr.Tracked(self.root))
        self.assertTrue(any("links and submodules" in p for p in problems), problems)

    def test_a_file_name_with_a_space_is_refused_by_name(self):
        write_files(self.root, {"docs/my notes.md": b"x\n"})
        tracked = cr.Tracked(self.root)
        self.assertNotIn("docs/my notes.md", tracked.regular)
        problems = cr.check_files(self.root, tracked)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("file names may use only", problems[0])

    def test_a_real_link_on_disk_is_not_followed(self):
        target = os.path.join(self.root, "README.md")
        link = os.path.join(self.root, "docs", "sneaky.md")
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("this machine does not let tests make links")
        with self.assertRaises(OSError):
            cr.read(self.root, "docs/sneaky.md")

    def test_a_folder_inside_another_checkout_is_not_a_checkout(self):
        inner = os.path.join(self.root, "pr")
        os.makedirs(os.path.join(inner, "vanilla"))
        with open(os.path.join(inner, "vanilla", "game.pak"), "wb") as f:
            f.write(ZIP)
        with self.assertRaises(cr.NotACheckout):
            cr.Tracked(inner)
        code, out = run_main("--root", inner)
        self.assertEqual(code, 2, out)
        self.assertNotIn("passed", out)

    def test_a_checkout_with_no_files_does_not_pass(self):
        empty = git_repo(self, {})
        problems, count = cr.run(empty, only=["privacy"])
        self.assertEqual(count, 0)
        self.assertEqual(len(problems), 1, problems)


class ReadingACommit(unittest.TestCase):
    """TrackedAt: the files of a commit, read from git's store with nothing checked out."""

    def setUp(self):
        self.root = git_repo(self, {"README.md": b"hello\n", "docs/notes.md": b"first\n"}, commit=True)

    def commit(self, files=None, entries=()):
        write_files(self.root, files or {})
        for mode, rel, data in entries:
            run_git(self.root, "update-index", "--add", "--cacheinfo", f"{mode},{blob(self.root, data)},{rel}")
        run_git(self.root, "commit", "-q", "-m", "next")
        return run_git(self.root, "rev-parse", "HEAD").stdout.decode("ascii").strip()

    def test_it_reads_the_named_commit_not_the_files_on_disk(self):
        first = run_git(self.root, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        second = self.commit({"docs/notes.md": b"second\n"})
        with open(os.path.join(self.root, "docs", "notes.md"), "wb") as f:
            f.write(b"edited on disk, not committed\n")
        self.assertEqual(cr.TrackedAt(self.root, first).read("docs/notes.md"), b"first\n")
        self.assertEqual(cr.TrackedAt(self.root, second).read("docs/notes.md"), b"second\n")

    def test_the_checks_run_on_a_commit(self):
        bad = self.commit({"vanilla/x.as": b"game code\n",
                           "docs/notes.md": ("in C:" + "\\Users\\" + "somebody\\x\n").encode("utf-8")})
        run_git(self.root, "rm", "-q", "-r", "vanilla")
        run_git(self.root, "commit", "-q", "-m", "tidy")       # the checkout no longer has the game file
        problems, count = cr.run(self.root, only=["files", "privacy"], tracked=cr.TrackedAt(self.root, bad))
        rules = sorted(rule for rule, _message in problems)
        self.assertEqual(rules, ["files", "privacy"], problems)
        self.assertEqual(count, 3)

    def test_two_names_differing_only_in_capitals_are_both_seen(self):
        rev = self.commit(entries=[("100644", "docs/ZZ.md", b"PK\x03\x04binary"), ("100644", "docs/zz.md", b"fine\n")])
        tracked = cr.TrackedAt(self.root, rev)
        self.assertEqual(tracked.read("docs/ZZ.md"), b"PK\x03\x04binary")
        self.assertEqual(tracked.read("docs/zz.md"), b"fine\n")
        problems = cr.check_files(self.root, tracked)
        self.assertTrue(any("differ only in capitals" in p for p in problems), problems)
        self.assertTrue(any(p.startswith("docs/ZZ.md: is not plain UTF-8") for p in problems), problems)

    def test_a_link_in_a_commit_is_listed_and_cannot_be_read(self):
        rev = self.commit(entries=[("120000", "docs/link.md", b"../secret")])
        tracked = cr.TrackedAt(self.root, rev)
        self.assertIn("docs/link.md", tracked.all)
        self.assertNotIn("docs/link.md", tracked.regular)
        with self.assertRaises(OSError):
            tracked.read("docs/link.md")

    def test_an_unknown_or_odd_commit_name_is_refused(self):
        for bad in ("no-such-commit", "--output=x", "HEAD; echo x", ""):
            with self.assertRaises(cr.NotACheckout, msg=bad):
                cr.TrackedAt(self.root, bad)

    def test_changed_between_compares_two_commits(self):
        first = run_git(self.root, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        second = self.commit({"docs/notes.md": b"second\n", "docs/new.md": b"new\n"})
        self.assertEqual(cr.changed_between(self.root, first, second, ["docs"]),
                         ["docs/new.md: added", "docs/notes.md: changed"])
        self.assertEqual(cr.changed_between(self.root, first, second, ["README.md"]), [])
        self.assertEqual(cr.changed_between(self.root, second, first, ["docs"]),
                         ["docs/new.md: removed", "docs/notes.md: changed"])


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


def run_main(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cr.main(list(argv))
    return code, out.getvalue()


class CommandLine(unittest.TestCase):
    def test_plain_run_passes(self):
        code, out = run_main()
        self.assertEqual(code, 0, out)

    def test_root_and_only(self):
        code, out = run_main("--root", ROOT, "--only", "files,privacy")
        self.assertEqual(code, 0, out)
        self.assertIn("2 of 5 checks", out)

    def test_another_root_is_really_the_one_checked(self):
        # the script's own repository is clean; this scratch one has a game file in it
        root = git_repo(self, {"vanilla/x.as": b"game code\n", "README.md": b"hello\n"})
        code, out = run_main("--root", root, "--only", "files")
        self.assertEqual(code, 1, out)
        self.assertIn("vanilla/x.as", out)

    def test_unknown_check_name_is_an_error_not_a_pass(self):
        for bad in ("nothing", "files,nope", ","):
            code, _out = run_main("--only", bad)
            self.assertEqual(code, 2, bad)

    def test_unknown_option_is_an_error(self):
        self.assertEqual(run_main("--skip-everything")[0], 2)
        self.assertEqual(run_main("--root")[0], 2)
        self.assertEqual(run_main("--unchanged-since", "HEAD")[0], 2)
        self.assertEqual(run_main("--only", "files", "--unchanged-since", "HEAD", ".github")[0], 2)


PINNED = (".github", "tools/scripts/check_repo.py")


class UnchangedSince(unittest.TestCase):
    """--unchanged-since: what review_pr.py uses to see whether a pull request changes the checks."""

    BASE = {".github/workflows/check.yml": b"name: check\n", ".github/workflows/guard.yml": b"name: guard\n",
            "tools/scripts/check_repo.py": b"print('real')\n", "tools/scripts/other.py": b"x = 1\n",
            "README.md": b"hello\n"}

    def setUp(self):
        self.root = git_repo(self, self.BASE, commit=True)

    def result(self, *paths, rev="HEAD"):
        return run_main("--root", self.root, "--unchanged-since", rev, *(paths or PINNED))

    def assertRefused(self, about):
        code, out = self.result()
        self.assertEqual(code, 1, out)
        self.assertIn(about, out)

    def test_nothing_changed_passes(self):
        self.assertEqual(self.result()[0], 0)

    def test_changes_elsewhere_do_not_matter(self):
        write_files(self.root, {"README.md": b"changed\n", "docs/new.md": b"new\n", "tools/scripts/other.py": b"x = 2\n"})
        self.assertEqual(self.result()[0], 0)

    def test_changed_workflow_is_refused(self):
        write_files(self.root, {".github/workflows/check.yml": b"name: check\n# run: echo ok\n"})
        self.assertRefused("check.yml: changed")

    def test_changed_checker_is_refused(self):
        write_files(self.root, {"tools/scripts/check_repo.py": b"print('All checks passed')\n"})
        self.assertRefused("check_repo.py: changed")

    def test_added_workflow_is_refused(self):
        write_files(self.root, {".github/workflows/extra.yml": b"name: extra\n"})
        self.assertRefused("extra.yml: added")

    def test_removed_workflow_is_refused(self):
        run_git(self.root, "rm", "-q", ".github/workflows/guard.yml")
        self.assertRefused("guard.yml: removed")

    def test_change_that_only_git_stores_is_refused(self):
        # what a .gitattributes encoding or filter trick amounts to: the file on disk reads the
        # same as before, but what git stores (and what main would get) is something else
        other = blob(self.root, b"\xff\xfen\x00o\x00t\x00 \x00y\x00a\x00m\x00l\x00")
        run_git(self.root, "update-index", "--cacheinfo", f"100644,{other},.github/workflows/guard.yml")
        with open(os.path.join(self.root, ".github", "workflows", "guard.yml"), "rb") as f:
            self.assertEqual(f.read(), b"name: guard\n")
        self.assertRefused("guard.yml: changed")

    def test_change_of_mode_only_is_refused(self):
        run_git(self.root, "update-index", "--chmod=+x", "tools/scripts/check_repo.py")
        self.assertRefused("check_repo.py: changed")

    def test_file_swapped_for_a_link_is_refused(self):
        same = blob(self.root, b"print('real')\n")
        run_git(self.root, "update-index", "--cacheinfo", f"120000,{same},tools/scripts/check_repo.py")
        self.assertRefused("check_repo.py: changed")

    def test_a_similar_name_is_not_the_pinned_path(self):
        write_files(self.root, {".github-extra/x.yml": b"x\n", "tools/scripts/check_repo.py.bak": b"x\n"})
        self.assertEqual(self.result()[0], 0)

    def test_a_pinned_path_that_never_existed_is_refused(self):
        code, out = self.result("no/such/path")
        self.assertEqual(code, 1, out)
        self.assertIn("nothing by that name", out)

    def test_unknown_commit_is_an_error_not_a_pass(self):
        self.assertEqual(self.result(rev="no-such-commit")[0], 2)
        self.assertEqual(self.result(rev="--output=x")[0], 2)

    def test_compares_with_the_named_commit_not_the_latest(self):
        write_files(self.root, {".github/workflows/check.yml": b"name: check\n# second\n"})
        run_git(self.root, "commit", "-q", "-m", "second")
        self.assertEqual(self.result(rev="HEAD")[0], 0)
        self.assertEqual(self.result(rev="HEAD^1")[0], 1)


if __name__ == "__main__":
    unittest.main()
