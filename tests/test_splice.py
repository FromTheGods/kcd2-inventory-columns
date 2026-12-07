"""Tests for tools/scripts/splice.py (our own code, put into the game's scripts at marker lines)
and for the check make_patches.py runs on src/ and src/ours/ before it writes a patch.

Made-up scripts only; no game files needed.

Run:  python -I -m unittest discover -s tests -v
"""
import importlib.util
import os
import shutil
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


sp = load("splice")
mp = load("make_patches")

GAME = "function Init()\n{\n   XsThing();\n}\n/*XS_OURS:list/planner.as*/\nfunction Other()\n{\n}\n"
OURS = "// ours\nfunction XsThing()\n{\n   return 1;\n}\n"


class Markers(unittest.TestCase):
    def test_a_marker_line_names_its_file(self):
        self.assertEqual(sp.marker_path("/*XS_OURS:list/planner.as*/"), "list/planner.as")
        self.assertEqual(sp.marker_path("   /*XS_OURS:shared/ItemView.members.as*/  \r\n"), "shared/ItemView.members.as")
        self.assertEqual(sp.markers(GAME), [(5, "list/planner.as")])

    def test_what_is_not_a_marker_line(self):
        for line in ("/*XS_DATA*/", "/*XS_OURS:*/", "/*XS_OURS:planner*/", "/*XS_OURS:list/planner.txt*/",
                     "/*XS_OURS:../x.as*/", "/*XS_OURS:list/../x.as*/", "/*XS_OURS:/abs/x.as*/",
                     "/*XS_OURS:list\\x.as*/", "/*XS_OURS:c:/x.as*/", "/*XS_OURS:list//x.as*/",
                     "/*XS_OURS:list/x..as*/", "/*XS_OURS:list/.as*/", "/*XS_OURS:list/x y.as*/",
                     "x = 1; /*XS_OURS:list/planner.as*/", "/*XS_OURS:list/planner.as*/ x = 1;",
                     "// /*XS_OURS:list/planner.as*/"):
            self.assertIsNone(sp.marker_path(line), line)


class Splice(unittest.TestCase):
    def test_the_file_takes_the_place_of_the_marker_line(self):
        text, used = sp.splice(GAME, {"list/planner.as": OURS}.__getitem__)
        self.assertEqual(used, ["list/planner.as"])
        self.assertEqual(text, GAME.replace("/*XS_OURS:list/planner.as*/\n", OURS))

    def test_a_script_without_markers_is_left_alone(self):
        plain = GAME.replace("/*XS_OURS:list/planner.as*/\n", "")
        self.assertEqual(sp.splice(plain, None), (plain, []))

    def test_the_script_keeps_its_own_line_endings(self):
        crlf = GAME.replace("\n", "\r\n")
        text, _used = sp.splice(crlf, lambda _path: OURS)
        self.assertEqual(text, GAME.replace("/*XS_OURS:list/planner.as*/\n", OURS).replace("\n", "\r\n"))
        text, _used = sp.splice(GAME, lambda _path: OURS.replace("\n", "\r\n"))
        self.assertNotIn("\r", text)

    def test_files_go_in_the_order_of_their_markers(self):
        game = "/*XS_OURS:a/two.as*/\n/*XS_OURS:a/one.as*/\n"
        text, used = sp.splice(game, lambda path: f"// {path}\n")
        self.assertEqual((text, used), ("// a/two.as\n// a/one.as\n", ["a/two.as", "a/one.as"]))

    def test_a_marker_on_the_last_line_without_a_line_ending(self):
        text, _used = sp.splice("a();\n/*XS_OURS:a/one.as*/", lambda _path: "b();\n")
        self.assertEqual(text, "a();\nb();")

    def test_a_file_asked_for_twice_is_an_error(self):
        with self.assertRaises(sp.SpliceError):
            sp.splice(GAME + "/*XS_OURS:list/planner.as*/\n", lambda _path: OURS)

    def test_a_spliced_file_cannot_splice_another(self):
        with self.assertRaises(sp.SpliceError):
            sp.splice(GAME, lambda _path: OURS + "/*XS_OURS:list/job.as*/\n")

    def test_a_missing_file_is_an_error_not_an_empty_splice(self):
        with self.assertRaises(KeyError):
            sp.splice(GAME, {}.__getitem__)


class OursByName(unittest.TestCase):
    def test_frame_code_of_ours_passes(self):
        text = OURS + "var g_XsTable = {s1:[2]};\nvar g_XsOther;\nfunction fc_xsCalled(a, b)\n{\n   var x = function()\n   {\n   };\n}\n"
        self.assertEqual(sp.foreign_lines("list/planner.as", text), [])

    def test_game_names_in_frame_code_are_found(self):
        text = OURS + "function Init()\n{\n}\nvar g_Data;\nInit();\ng_XsThing = 1;\nfunction xsLower()\n{\n}\n"
        self.assertEqual([n for n, _line in sp.foreign_lines("list/planner.as", text)], [6, 9, 10, 11, 12])

    def test_members_of_ours_pass(self):
        text = ("   // ours\n   var X0;\n   var XKind;\n   static var XS_NONE = -99999;\n   static var XS_MAP = null;\n"
                "/*XS_DATA*/\n   static function XsBuild()\n   {\n      var m = {};\n   }\n   function XsApply(key)\n   {\n   }\n")
        self.assertEqual(sp.foreign_lines("shared/InventoryItem.members.as", text), [])

    def test_game_names_among_members_are_found(self):
        text = ("   var Weight;\n   static var FIRST_FRAME = 1;\n   function InventoryItem(id)\n   {\n   }\n"
                "function XsThing()\n{\n}\n  var X0;\n")
        self.assertEqual([n for n, _line in sp.foreign_lines("shared/InventoryItem.members.as", text)], [1, 2, 3, 6, 7, 8, 9])

    def test_ways_round_the_names_rule_are_found(self):
        ok = "function XsA(a, b)\n{\n   return a;\n}\nvar g_XsB = {s1:[2]};\n"
        self.assertEqual(sp.foreign_lines("list/planner.as", ok), [])
        cases = {
            "a lone carriage return hides a second line": "// note\rfunction OnDoubleClick()\n{\n}\n",
            "a game function indented by one space": " function OnDoubleClick()\n {\n }\n",
            "an indented line outside any function": "   Init();\n",
            "a second statement on a variable line": "var g_XsA = 0; Init();\n",
            "something after a function's bracket": "function XsA() {} Init()\n",
            "a body line that is not indented deeper": "function XsA()\n{\n Init();\n}\n",
            "a function opened inside a function": "function XsA()\n{\nfunction XsB()\n{\n}\n}\n",
            "a closing bracket with nothing open": "}\n",
        }
        for why, text in cases.items():
            self.assertNotEqual(sp.foreign_lines("list/planner.as", text), [], why)

    def test_ways_round_the_names_rule_among_members_are_found(self):
        ok = "   static var XS_A = [1,2];\n   function XsA(a)\n   {\n      return a;\n   }\n"
        self.assertEqual(sp.foreign_lines("shared/ItemView.members.as", ok), [])
        cases = {
            "a member indented by four spaces": "    function Update()\n    {\n    }\n",
            "a body line outside any member": "      Update();\n",
            "a second statement on a variable line": "   static var XS_A = 0; Update();\n",
            "a lone carriage return": "   // note\r   function Update()\n",
        }
        for why, text in cases.items():
            self.assertNotEqual(sp.foreign_lines("shared/ItemView.members.as", text), [], why)

    def test_defined_lists_top_level_functions(self):
        text = OURS + "   static function XsBuild()\n   {\n   }\n   function XsRow(mc)\n   {\n      var f = function()\n      {\n      };\n   }\n"
        self.assertEqual(sp.defined(text), ["XsThing", "XsBuild", "XsRow"])


class SrcAndOursFit(unittest.TestCase):
    """make_patches.ours_problems: src/ and src/ours/ must fit before a patch is written."""

    def setUp(self):
        self.src = tempfile.mkdtemp(prefix="splice_test_")
        self.addCleanup(shutil.rmtree, self.src)
        self.script = sorted(rel for rel in mp.MAPPING if rel.endswith(".as"))[0]
        self.put(self.script, GAME)
        self.put("ours/list/planner.as", OURS)

    def put(self, rel, text):
        path = os.path.join(self.src, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def assertOneProblem(self, about):
        problems = mp.ours_problems(self.src)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(about, problems[0])

    def test_marker_and_file_that_fit_pass(self):
        self.assertEqual(mp.ours_problems(self.src), [])

    def test_a_marker_without_its_file_is_reported(self):
        os.remove(os.path.join(self.src, "ours", "list", "planner.as"))
        self.assertOneProblem("does not exist")

    def test_a_file_without_a_marker_is_reported(self):
        self.put("ours/list/extra.as", "function XsExtra()\n{\n}\n")
        self.assertOneProblem("extra.as: no marker line")

    def test_a_file_asked_for_twice_is_reported(self):
        self.put(self.script, GAME + "/*XS_OURS:list/planner.as*/\n")
        self.assertOneProblem("already asked for")

    def test_a_built_script_copied_back_is_reported(self):
        self.put(self.script, GAME + OURS)
        self.assertOneProblem("defines XsThing")

    def test_our_folder_gets_no_patch_of_its_own(self):
        self.assertNotIn("ours/list/planner.as", mp.src_files(self.src))


class RealFiles(unittest.TestCase):
    def test_every_real_file_of_ours_holds_only_our_names(self):
        top = os.path.join(ROOT, "src", "ours")
        found = 0
        for d, _dirs, names in os.walk(top):
            for n in names:
                rel = os.path.relpath(os.path.join(d, n), top).replace(os.sep, "/")
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    self.assertEqual(sp.foreign_lines(rel, f.read()), [], rel)
                found += 1
        self.assertGreater(found, 0, "src/ours is empty or missing")


if __name__ == "__main__":
    unittest.main()
