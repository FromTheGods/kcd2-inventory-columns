"""Tests for tools/scripts/crash_report.py (how a session ended, read from its log and dump).

Every log and dump here is made up in this file: the shape is the game's, the content is not.

Run:  python -I -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
import os
import shutil
import struct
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


cr = load("crash_report")

BUILD = "release_1_5_1308617_856"
HEAD = f"""BackupNameAttachment=" Build(0) 01 Jan 30 (20 00 00)"  -- used by backup system

Log Started at 2030-01-01  20:00:00
Build info:
* configuration: Made up
* description: {BUILD}
Executable: D:\\Games\\steamapps\\common\\Game\\Bin\\Game.exe
[Mod] 2 mods loaded from mods/
[Mod] mods/mod_order.txt not found
[Mod] 'D:\\Games\\steamapps\\workshop\\content\\1\\111' is not limited to any game version, it will be enabled
[Mod] 'D:\\Games\\steamapps\\workshop\\content\\1\\222' supports game version '1.5.6' by wildcard '1.5.6*', it will be enabled
Displayed build info: 1.5.6
Timestamp: 20:00:20
Loading saved game '%USER%/saves/playline0/a.whs' ...
SaveEntities: 10 entities saved.
"""
QUIT = "CSystem::Quit invoked from thread 1 (main is 1), reason: Quit requested by the menu, exit code: 0\n"
ERROR = """=============================================================================
*ERROR
=============================================================================
Something broke.Something broke.

Local time is 21:10:30 01/01/30, system running for 10 minutes
32000MB physical memory installed, 9000MB available, 50000MB total page file, 1500MB available page file, 72 percent of memory in use
"""
OLD_MOD = """[InventoryColumns] loaded
[InventoryColumns] plan goal 1 items 26 score now 1 planned 2
[InventoryColumns] done goal 1: 2 changed [changed 2, refused 0, steps 7]
"""
NEW_MOD = """[InventoryColumns] 20:00:15 loaded 0.12.0
[InventoryColumns] 21:00:00 open inventory
[InventoryColumns] 21:00:05 start goal 2 outfit 0
[InventoryColumns] 21:00:06 plan goal 2 items 26 score now 1 planned 2
[InventoryColumns] 21:00:09 done goal 2: 1 changed [changed 1, refused 0, steps 6]
[InventoryColumns] 21:00:20 closed inventory
[InventoryColumns] 21:10:00 open chest
"""


def minidump(base, size, crash_at, stack_values, name="C:\\Game\\Bin\\WHGame.dll"):
    """A made-up Windows minidump with one module, a crash record and the crashed stack."""
    rsp = 0x1000_0000
    wide = name.encode("utf-16-le")
    header_size, dirs = 32, 3 * 12
    at = header_size + dirs
    name_at = at
    name_blob = struct.pack("<I", len(wide)) + wide + b"\0\0"
    at += len(name_blob)
    mods_at = at
    module = struct.pack("<QIIII", base, size, 0, 0x6A350E20, name_at) + bytes(108 - 24)
    mods_blob = struct.pack("<I", 1) + module
    at += len(mods_blob)
    ctx_at = at
    ctx = bytearray(1232)
    struct.pack_into("<Q", ctx, 0x98, rsp)
    at += len(ctx)
    exc_at = at
    record = struct.pack("<IIQQII", 0xC0000005, 0, 0, crash_at, 0, 0) + bytes(15 * 8)
    exc_blob = struct.pack("<II", 77, 0) + record + struct.pack("<II", len(ctx), ctx_at)
    at += len(exc_blob)
    stack_at = at
    stack = b"".join(struct.pack("<Q", v) for v in stack_values)
    at += len(stack)
    mem_at = at
    # the stack range starts 16 bytes below the stack pointer: those two values must be skipped
    mem_blob = struct.pack("<I", 1) + struct.pack("<QII", rsp - 16, len(stack), stack_at)
    header = struct.pack("<4sIIIIIQ", b"MDMP", 0xA793, 3, header_size, 0, 0, 0)
    table = (struct.pack("<III", 4, len(mods_blob), mods_at) + struct.pack("<III", 6, len(exc_blob), exc_at)
             + struct.pack("<III", 5, len(mem_blob), mem_at))
    return header + table + name_blob + mods_blob + bytes(ctx) + exc_blob + stack + mem_blob


class Endings(unittest.TestCase):
    def test_a_normal_quit(self):
        log = cr.parse_log(HEAD + QUIT)
        self.assertEqual(log["ending"], "quit")
        self.assertEqual(log["quit"], ("Quit requested by the menu", 0))
        self.assertIn("quit normally", cr.ending_words(log))

    def test_a_crash_with_the_games_error(self):
        log = cr.parse_log(HEAD + ERROR)
        self.assertEqual(log["ending"], "error")
        self.assertEqual(log["error"], "Something broke.")        # printed twice by the game, said once
        self.assertEqual(log["crash_time"], "21:10:30")
        self.assertEqual((log["memory"], log["page_file_free_mb"]), (72, 1500))
        text = "\n".join(cr.describe(log))
        self.assertIn("CRASHED", text)
        self.assertIn("70 minutes in", text)
        self.assertIn("nearly out", text)

    def test_a_log_that_just_stops(self):
        log = cr.parse_log(HEAD)
        self.assertEqual(log["ending"], "stops")
        self.assertIn("just stops", cr.ending_words(log))
        # seen 2026-12-24: read while the game was still up, the log looks the same
        self.assertIn("still running", cr.ending_words(log))
        frozen = cr.parse_log(HEAD + "[Fence] WaitForFence(CPU) TIMED OUT\n" * 3)
        self.assertEqual(frozen["gpu_timeouts"], 3)
        self.assertIn("graphics card", cr.ending_words(frozen))

    def test_the_facts_at_the_top(self):
        log = cr.parse_log(HEAD + QUIT)
        self.assertEqual(log["started"], ("2030-01-01", "20:00:00"))
        self.assertEqual((log["build"], log["version"], log["store"]), (BUILD, "1.5.6", "Steam"))
        self.assertEqual(log["mods"], ["111", "222"])
        self.assertIs(log["mod_order"], False)
        self.assertEqual((log["loads"], log["saves"]), (1, 1))

    def test_an_error_text_that_is_not_doubled_stays_whole(self):
        self.assertEqual(cr.dedupe("abab"), "ab")
        self.assertEqual(cr.dedupe("abcd"), "abcd")
        self.assertEqual(cr.dedupe("abc"), "abc")
        self.assertEqual(cr.dedupe(""), "")


class TheMod(unittest.TestCase):
    def test_a_session_without_the_mod(self):
        text = "\n".join(cr.describe(cr.parse_log(HEAD + QUIT)))
        self.assertIn("was not running", text)

    def test_lines_of_a_version_without_clock_times(self):
        log = cr.parse_log(HEAD + OLD_MOD + ERROR)
        state = cr.mod_state(log)
        self.assertTrue(state["loaded"])
        self.assertIsNone(state["version"])
        self.assertEqual((state["runs"], state["job"]), (1, None))
        text = "\n".join(cr.describe(log))
        self.assertIn("writes no clock times", text)
        self.assertIn("nearest time before it in the log is 20:00:20", text)

    def test_lines_with_clock_times_and_screens(self):
        log = cr.parse_log(HEAD + NEW_MOD + ERROR)
        state = cr.mod_state(log)
        self.assertEqual(state["version"], "0.12.0")
        self.assertEqual(state["screens"], ["chest"])
        self.assertEqual((state["runs"], state["job"]), (1, None))   # start and plan are one run
        text = "\n".join(cr.describe(log))
        self.assertIn("that was 30 seconds before the crash", text)
        self.assertIn("screen open at the end: chest", text)
        self.assertIn("auto equip at the end: not running", text)

    def test_a_run_that_never_finished(self):
        cut = NEW_MOD.split("[InventoryColumns] 21:00:09")[0]
        state = cr.mod_state(cr.parse_log(HEAD + cut + ERROR))
        self.assertEqual(state["job"], 2)
        self.assertEqual(state["screens"], ["inventory"])
        self.assertIn("RUNNING, goal 2", "\n".join(cr.describe(cr.parse_log(HEAD + cut + ERROR))))

    def test_an_error_the_mod_caught_itself(self):
        log = cr.parse_log(HEAD + NEW_MOD + "[InventoryColumns] 21:10:05 ERROR in OnXsEvent: boom\n" + QUIT)
        self.assertEqual(len(cr.mod_state(log)["errors"]), 1)
        self.assertIn("caught an error of its own", "\n".join(cr.describe(log)))

    def test_the_system_details_written_at_the_start_are_not_a_crash(self):
        # seen in game 2026-12-24: every log has this block near the top, crash or not
        start = ("Local time is 00:13:23 12/24/26, system running for 17203 minutes\n"
                 "32675MB physical memory installed, 12336MB available, 49058MB total page file, "
                 "14253MB available page file\n")
        quit_line = "CSystem::Quit invoked from thread 1 (main is 1), reason: WM_CLOSE, exit code: 0\n"
        log = cr.parse_log(HEAD + start + "[InventoryColumns] 00:17:21 closed trader\n" + quit_line)
        self.assertIsNone(log["crash_time"])
        self.assertFalse(log["memory_at_crash"])
        said = "\n".join(cr.describe(log))
        self.assertIn("when the game started: 14253 MB of page file left", said)
        self.assertNotIn("before the crash", said)
        self.assertNotIn("minutes in", said)
        crashed = cr.parse_log(HEAD + start + "=====\n*ERROR\n=====\nboom.boom.\n"
                               "Local time is 01:13:23 12/24/26, system running for 17263 minutes\n"
                               "32675MB physical memory installed, 900MB available, 49058MB total page file, "
                               "1620MB available page file\n97 percent of memory in use\n")
        self.assertEqual(crashed["crash_time"], "01:13:23")
        self.assertTrue(crashed["memory_at_crash"])
        self.assertIn("at the crash: 1620 MB of page file left", "\n".join(cr.describe(crashed)))

    def test_mods_are_named_by_their_own_id_when_the_log_has_it(self):
        mods = ("[Mod] 'c:/steam/workshop/content/1771300/3852185579/' supports game version 1.5.6, it will be enabled\n"
                "[Mod] 'c:/steam/workshop/content/1771300/3831870275/' is not limited to any game version, it will be enabled\n")
        ids = ("Loading lua init script for mod bulkforge ...\n"
               "Loading lua init script for mod inventory_columns ...\n")
        top = "Log Started at 2030-01-01  20:00:00\n"
        self.assertIn("2 on (mod_order.txt not mentioned): bulkforge, inventory_columns",
                      "\n".join(cr.describe(cr.parse_log(top + mods + ids))))
        self.assertIn("2 on (mod_order.txt not mentioned): 3852185579, 3831870275",
                      "\n".join(cr.describe(cr.parse_log(top + mods))))

    def test_a_quit_line_after_the_error_block_is_still_a_crash(self):
        text = (HEAD + "=====\n*ERROR\n=====\nboom.boom.\nLocal time is 22:01:06 12/23/26\n"
                "CSystem::Quit invoked from thread 1 (main is 1), reason: fatal, exit code: 1\n")
        log = cr.parse_log(text)
        self.assertEqual(log["ending"], "error")
        self.assertEqual(log["error"], "boom.")
        self.assertIn("CRASHED", cr.ending_words(log))

    def test_two_screens_open_at_once_and_a_close_without_an_open(self):
        lines = ("[InventoryColumns] 21:00:00 loaded 0.12.0\n[InventoryColumns] 21:00:01 closed chest\n"
                 "[InventoryColumns] 21:00:02 open trader\n[InventoryColumns] 21:00:03 open trader\n"
                 "[InventoryColumns] 21:00:04 open chest\n")
        self.assertEqual(cr.mod_state(cr.parse_log(HEAD + lines))["screens"], ["trader", "chest"])
        self.assertIn("screen open at the end: trader, chest", "\n".join(cr.describe(cr.parse_log(HEAD + lines))))

    def test_a_run_that_crosses_midnight(self):
        self.assertEqual(cr.gap_seconds("23:59:50", "00:00:10"), 20)
        self.assertEqual(cr.gap_seconds("10:00:00", "10:01:05"), 65)


class Places(unittest.TestCase):
    BASE = 0x7FF8_0000_0000

    def test_the_crash_reporters_address_is_from_the_start_of_the_code(self):
        self.assertEqual(cr.parse_report("... MFA: WHGame!00713aca\n"), ("WHGame.dll", 0x714ACA))
        self.assertEqual(cr.parse_report("<a><MFA>WHGame!00713aca</MFA></a>"), ("WHGame.dll", 0x714ACA))
        self.assertEqual(cr.parse_report("MFA: KERNELBASE!000c46ca"), ("KERNELBASE.dll", 0xC56CA))
        self.assertIsNone(cr.parse_report("nothing of the kind"))

    def test_a_reported_address_in_a_known_place(self):
        log = cr.parse_log(HEAD)
        text = "\n".join(cr.describe(log, reported=cr.parse_report("MFA: WHGame!00713aca")))
        self.assertIn("Known:    YES, 'script function called after it was freed'", text)

    def test_a_dump_whose_stack_passes_through_a_known_place(self):
        data = minidump(self.BASE, 0x600_0000, 0x7FF9_0000_1234,
                        [self.BASE + 0x111, self.BASE + 0x222,          # below the stack pointer: skipped
                         5, self.BASE + 0x245A50A, self.BASE + 0x715F19, 0x7FF9_0000_0000])
        dump = cr.parse_dump(data)
        self.assertEqual((dump["code"], dump["address"], dump["thread"]), (0xC0000005, 0x7FF9_0000_1234, 77))
        self.assertEqual(dump["stack"], [("WHGame.dll", 0x245A50A), ("WHGame.dll", 0x715F19)])
        text = "\n".join(cr.describe(cr.parse_log(HEAD + ERROR), dump=dump))
        self.assertIn("Known:    YES, 'script table freed twice'", text)

    def test_a_dump_that_died_somewhere_new(self):
        dump = cr.parse_dump(minidump(self.BASE, 0x600_0000, self.BASE + 0x10, [self.BASE + 0x20]))
        text = "\n".join(cr.describe(cr.parse_log(HEAD + ERROR), dump=dump))
        self.assertIn("at WHGame.dll+0x10", text)
        self.assertIn("Known:    no, this place has not been seen", text)

    def test_another_game_build_is_not_judged_by_this_ones_addresses(self):
        log = cr.parse_log((HEAD + ERROR).replace(BUILD, "release_9_9"))
        text = "\n".join(cr.describe(log, reported=("WHGame.dll", 0x714ACA)))
        self.assertIn("Known:    cannot tell", text)

    def test_another_modules_address_is_never_a_known_place(self):
        self.assertIsNone(cr.known_place(BUILD, [("Other.dll", 0x714ACA)]))
        self.assertIsNone(cr.known_place(BUILD, [("WHGame.dll", 0x714C61)]))    # one past the end
        self.assertIsNotNone(cr.known_place(BUILD, [("whgame.dll", 0x714A70)]))

    def test_a_file_that_is_not_a_dump(self):
        with self.assertRaises(ValueError):
            cr.parse_dump(b"not a dump at all")


class Scan(unittest.TestCase):
    def test_a_folder_of_logs_sorted_by_how_they_ended(self):
        folder = tempfile.mkdtemp()
        try:
            for name, text in (("a.log", HEAD + QUIT), ("b.log", HEAD + ERROR), ("c.log", HEAD),
                               ("notes.txt", "not a log")):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(text)
            out = cr.scan(folder)
            self.assertEqual(out[-1], "3 logs: 1 quit normally, 1 crashed with an error, 1 just stop")
            self.assertEqual([line.split(":")[0] for line in out[:-1]], ["b.log", "c.log"])
        finally:
            shutil.rmtree(folder)

    def test_the_command_line(self):
        folder = tempfile.mkdtemp()
        try:
            path = os.path.join(folder, "kcd.log")
            with open(path, "w", encoding="utf-8") as f:
                f.write(HEAD + QUIT)
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                self.assertEqual(cr.main([path]), 0)
                self.assertEqual(cr.main(["--scan", folder]), 0)
            self.assertIn("quit normally", said.getvalue())
            self.assertIn("1 logs: 1 quit normally", said.getvalue())
        finally:
            shutil.rmtree(folder)


if __name__ == "__main__":
    unittest.main()
