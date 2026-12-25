"""Tests for the patch tools, on made-up files (no game files needed).

Run:  python -I -m unittest discover -s tests -v
"""
import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ap = load("apply_patches")
mp = load("make_patches")

VANILLA = b"line one\r\nline two\r\nline three\r\nline four\r\n"
EDITED = b"line one\nline 2\nan added line\nline three\nline four\nand one at the end\n"


def round_trip(vanilla, edited):
    data = mp.make_patch("some/file.as", "as/Screen/file.as", vanilla, edited)
    patch = ap.parse_patch(data, "test.patch")
    return data, patch, ap.apply_patch(patch, vanilla, "test.patch")


class RoundTrip(unittest.TestCase):
    def check(self, vanilla, edited):
        _data, _patch, rebuilt = round_trip(vanilla, edited)
        self.assertEqual(rebuilt, edited)

    def test_crlf_game_file_lf_edit(self):
        self.check(VANILLA, EDITED)

    def test_nothing_changed(self):
        self.check(VANILLA, VANILLA)

    def test_everything_replaced(self):
        self.check(VANILLA, b"completely\ndifferent\n")

    def test_no_final_line_ending(self):
        self.check(VANILLA, b"line one\nline two")

    def test_byte_order_mark_kept(self):
        self.check(VANILLA, ap.BOM + EDITED)

    def test_mixed_line_endings_kept(self):
        self.check(VANILLA, b"line one\r\nline 2\nline three\rline four\n")

    def test_empty_game_file(self):
        self.check(b"", b"all new\n")

    def test_bytes_that_are_not_utf8(self):
        self.check(b"caf\xe9\r\nplain\r\n", b"caf\xe9 au lait\nplain\n\xff\xfe\n")

    def test_lines_that_look_like_patch_syntax(self):
        self.check(b"@ -1,1 +1,1\r\n---\r\n+plus\r\n-minus\r\n", b"---\n+plus\n# hash\n@ -9,9 +9,9\n-minus\n")


class PatchContents(unittest.TestCase):
    def test_only_changed_game_lines_are_in_the_patch(self):
        data, patch, _ = round_trip(VANILLA, EDITED)
        removed = [ln for h in patch["hunks"] for ln in h["removed"]]
        self.assertEqual(removed, [b"line two"])
        for untouched in (b"line one", b"line three", b"line four"):
            self.assertNotIn(b"\n-" + untouched + b"\n", data)
            self.assertNotIn(b"\n+" + untouched + b"\n", data)

    def test_header_names_target_and_source(self):
        _data, patch, _ = round_trip(VANILLA, EDITED)
        self.assertEqual(patch["target"], "some/file.as")
        self.assertEqual(patch["vanilla"], "as/Screen/file.as")
        self.assertEqual(patch["vanilla-sha256"], ap.sha256(VANILLA))
        self.assertEqual(patch["result-sha256"], ap.sha256(EDITED))

    def test_patch_survives_a_crlf_checkout(self):
        data, _patch, _ = round_trip(VANILLA, EDITED)
        as_crlf = data.replace(b"\n", b"\r\n")
        self.assertEqual(ap.apply_patch(ap.parse_patch(as_crlf, "crlf.patch"), VANILLA, "crlf.patch"), EDITED)


class Refusals(unittest.TestCase):
    def setUp(self):
        self.data, self.patch, _ = round_trip(VANILLA, EDITED)

    def test_other_game_version_is_refused(self):
        with self.assertRaises(ap.PatchError):
            ap.apply_patch(self.patch, VANILLA.replace(b"four", b"4"), "test.patch")

    def test_changed_removed_line_is_refused(self):
        bad = self.data.replace(b"\n-line two\n", b"\n-line 2wo\n")
        self.assertNotEqual(bad, self.data)
        with self.assertRaises(ap.PatchError):
            ap.apply_patch(ap.parse_patch(bad, "bad.patch"), VANILLA, "bad.patch")

    def test_changed_added_line_is_refused(self):
        bad = self.data.replace(b"\n+an added line\n", b"\n+a different line\n")
        self.assertNotEqual(bad, self.data)
        with self.assertRaises(ap.PatchError):
            ap.apply_patch(ap.parse_patch(bad, "bad.patch"), VANILLA, "bad.patch")

    def test_not_a_patch_file(self):
        with self.assertRaises(ap.PatchError):
            ap.parse_patch(b"just some text\n", "x.patch")

    def test_header_without_end_is_refused(self):
        with self.assertRaises(ap.PatchError):
            ap.parse_patch(ap.MAGIC + b"\ntarget: a\n", "x.patch")

    def test_paths_cannot_leave_their_folder(self):
        for bad in ("../outside.as", "/abs/path.as", "a/../../b.as", "C:/x.as", "a\\b.as", ""):
            with self.assertRaises(ap.PatchError, msg=bad):
                ap.safe_rel(bad, "target")


class OtherModsFiles(unittest.TestCase):
    """Patches made against another mod's files (the Engine Tweaks build) are optional."""

    def setUp(self):
        import contextlib, io, tempfile
        self.quiet = lambda: contextlib.redirect_stdout(io.StringIO())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        for name in ("vanilla", "patches", "src"):
            os.makedirs(os.path.join(self.root, name))

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def write(self, data, *parts):
        os.makedirs(os.path.dirname(self.path(*parts)), exist_ok=True)
        with open(self.path(*parts), "wb") as f:
            f.write(data)

    def put_patches(self):
        self.write(VANILLA, "vanilla", "as", "Screen", "file.as")
        self.write(mp.make_patch("some/file.as", "as/Screen/file.as", VANILLA, EDITED),
                   "patches", "some", "file.as.patch")
        self.write(mp.make_patch("et/some/file.as", ap.OPTIONAL_BASE + "as/Screen/file.as", VANILLA, EDITED),
                   "patches", "et", "some", "file.as.patch")

    def apply(self):
        with self.quiet():
            return ap.main([self.path("vanilla"), self.path("patches"), self.path("src")])

    def test_the_two_tools_agree_on_the_folder(self):
        self.assertEqual(ap.OPTIONAL_BASE, mp.OPTIONAL_BASE)

    def test_without_the_other_mods_files_its_patches_are_skipped(self):
        self.put_patches()
        self.assertEqual(self.apply(), 0)
        self.assertTrue(os.path.isfile(self.path("src", "some", "file.as")))
        self.assertFalse(os.path.exists(self.path("src", "et")))

    def test_with_the_other_mods_files_its_patches_are_applied(self):
        self.put_patches()
        self.write(VANILLA, "vanilla", "et", "as", "Screen", "file.as")
        self.assertEqual(self.apply(), 0)
        with open(self.path("src", "et", "some", "file.as"), "rb") as f:
            self.assertEqual(f.read(), EDITED)

    def test_with_the_folder_there_a_missing_file_is_still_an_error(self):
        self.put_patches()
        os.makedirs(self.path("vanilla", "et"))
        self.assertEqual(self.apply(), 1)
        self.assertFalse(os.path.exists(self.path("src", "some")))

    def test_making_patches_leaves_the_other_build_out_when_its_files_are_absent(self):
        main = {t: v for t, v in mp.MAPPING.items() if not v.startswith(mp.OPTIONAL_BASE)}
        self.assertLess(len(main), len(mp.MAPPING))
        self.assertEqual(mp.wanted(self.path("vanilla"), self.path("src")), main)
        os.makedirs(self.path("vanilla", "et"))
        self.assertEqual(mp.wanted(self.path("vanilla"), self.path("src")), mp.MAPPING)


if __name__ == "__main__":
    unittest.main()
