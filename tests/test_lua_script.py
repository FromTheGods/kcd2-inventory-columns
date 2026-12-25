"""Runs the mod's real script (src/lua/inventory_columns.lua) in Lua 5.1 with a stand-in for the game.

The game is not needed: the few things the script uses (System, UIAction, player) are made up
here, and every line the script would write to the game's log is collected and checked.

Needs a Lua 5.1 on the PATH (lua5.1, lua51, lua or luajit). Without one these tests are skipped;
the "lua" check on GitHub installs it and sets XS_NEED_LUA=1, which turns a skip into a failure.

    python -I -m unittest discover -s tests -p "test_lua_script.py"
"""
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "src", "lua", "inventory_columns.lua")

_spec = importlib.util.spec_from_file_location(
    "crash_report", os.path.join(ROOT, "tools", "scripts", "crash_report.py"))
cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cr)

# The game, as far as the script can tell. Everything the script writes or calls is kept in
# OUT, in order: "L <log line>" and "C <call>".
GAME = r"""
OUT = {}
local function put(kind, text) OUT[#OUT + 1] = kind .. " " .. text end
BREAK = {}   -- names of game functions that raise an error when called
local function maybe_break(name) if BREAK[name] then error("boom in " .. name) end end
COMMANDS = {}   -- console commands the script registered: name -> the Lua text the game runs
FILES = {}      -- config files in the game's folder: name -> its lines
System = {
    LogAlways = function(text) put("L", text) end,
    AddCCommand = function(name, code, help)
        maybe_break("AddCCommand")
        put("C", "command " .. name .. " = " .. code)
        COMMANDS[name] = code
    end,
    -- The console, as seen in game 1.5.6: "exec <file>" runs a file's lines as commands (a file
    -- that is not there does nothing); a command made with AddCCommand has %line swapped for
    -- what was typed after its name, in double quotes, and is then run as Lua.
    ExecuteCommand = function(text)
        maybe_break("ExecuteCommand")
        put("C", "exec " .. text)
        local name, rest = string.match(text, "^(%S+)%s*(.-)%s*$")
        if name == "exec" then
            for _, line in ipairs(FILES[rest] or {}) do System.ExecuteCommand(line) end
        elseif COMMANDS[name] then
            local code = string.gsub(COMMANDS[name], "%%line", function() return '"' .. rest .. '"' end)
            assert(loadstring(code))()
        end
    end,
    -- the game's clock, as seen in game 1.5.6 (year counts from 1900, mon from 0)
    GetLocalOSTime = function()
        return { hour = 7, min = 5, sec = 9, mday = 24, mon = 11, year = 126, wday = 4, yday = 357, isdst = 1 }
    end,
}
UIAction = {
    RegisterElementListener = function(tbl, element, id, event, fn)
        maybe_break("listen " .. element)
        put("C", "listen " .. element .. " " .. tostring(id) .. " " .. event .. " -> " .. fn)
    end,
    CallFunction = function(element, id, fn, ...)
        maybe_break(fn)
        local a = { ... }
        for i = 1, #a do a[i] = tostring(a[i]) end
        put("C", "call " .. element .. " " .. tostring(id) .. " " .. fn .. "(" .. table.concat(a, ",") .. ")")
    end,
}
LEVELS = { strength = 14.9, agility = 11.2 }
DERIVED = { charisma = 12.345, con = -0.25, vib = 0.1, noi = 0.4567 }
player = { soul = {
    GetStatLevel = function(self, name) return LEVELS[name] end,
    GetDerivedStat = function(self, name) return DERIVED[name] end,
} }
-- what the list screen and the chest screen send
function list(msg, id) InventoryColumns:OnXsEvent("ApseInventoryList", id or 3, "OnXsEvent", { [0] = msg }) end
function chest(event) InventoryColumns:OnXsTransferEvent("ItemTransfer", 0, event, {}) end
-- what a player types in the console
function console(text) System.ExecuteCommand(text) end
"""


def find_lua():
    for name in ("lua5.1", "lua51", "lua", "luajit"):
        path = shutil.which(name)
        if not path:
            continue
        try:
            said = subprocess.run([path, "-v"], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if re.search(r"Lua 5\.1|LuaJIT", said.stdout + said.stderr):
            return path
    return None


LUA = find_lua()


class Script(unittest.TestCase):
    def setUp(self):
        if not LUA:
            if os.environ.get("XS_NEED_LUA"):
                self.fail("no Lua 5.1 on the PATH, and XS_NEED_LUA says there must be one")
            self.skipTest("no Lua 5.1 on this machine")

    def run_script(self, before="", after=""):
        """Loads the script as the game does, with `before` run first and `after` afterwards.

        Returns (log lines without the "[InventoryColumns] " in front, calls into the game)."""
        with open(SCRIPT, encoding="utf-8") as f:
            source = f.read()
        self.assertEqual(source.count("@VERSION@"), 1)
        with tempfile.TemporaryDirectory() as folder:
            mod = os.path.join(folder, "inventory_columns.lua")
            with open(mod, "w", encoding="utf-8", newline="\n") as f:
                f.write(source.replace("@VERSION@", "9.9.9"))   # what build.py does when it packs
            main = os.path.join(folder, "main.lua")
            with open(main, "w", encoding="utf-8", newline="\n") as f:
                f.write(GAME + "\n" + before + "\ndofile(arg[1])\n" + after
                        + "\nfor _, line in ipairs(OUT) do print(line) end\n")
            done = subprocess.run([LUA, main, mod], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        log, calls = [], []
        for line in done.stdout.splitlines():
            if line.startswith("L "):
                self.assertTrue(line.startswith("L [InventoryColumns] "), line)
                log.append(line[len("L [InventoryColumns] "):])
            elif line.startswith("C "):
                calls.append(line[2:])
            else:
                self.fail("the script printed something of its own: " + line)
        return log, calls

    def no_clock(self, lines):
        """The lines with the clock time taken off; fails if one has none."""
        out = []
        for line in lines:
            self.assertRegex(line, r"^\d\d:\d\d:\d\d ", "no clock time on: " + line)
            out.append(line[9:])
        return out

    def test_loading_sets_up_listeners_and_keys_and_says_its_version(self):
        log, calls = self.run_script()
        self.assertEqual(self.no_clock(log), ["loaded 9.9.9"])
        self.assertIn("listen ApseInventoryList -1 OnXsEvent -> OnXsEvent", calls)
        self.assertIn("listen ItemTransfer -1 OnOpened -> OnXsTransferEvent", calls)
        self.assertIn("listen ItemTransfer -1 OnClosed -> OnXsTransferEvent", calls)
        self.assertEqual([c for c in calls if c.startswith("exec bind ")],
                         ["exec bind f6 xs_equip_protection", "exec bind f7 xs_equip_charisma",
                          "exec bind f8 xs_equip_stealth", "exec bind f9 xs_equip_balanced",
                          "exec bind f10 xs_equip_all_outfits"])
        self.assertIn("command xs_equip_all_outfits = InventoryColumns.Equip(9)", calls)
        self.assertIn("command xs_dump = InventoryColumns.Equip(200)", calls)

    def test_a_screen_is_written_once_when_it_opens_and_once_when_it_closes(self):
        log, calls = self.run_script(after="""
            list("player:inventory") list("player:inventory") list("idle:inventory") list("idle:inventory")
            list("player:trader") list("idle:trader")
            list("idle:never_opened")
        """)
        self.assertEqual(self.no_clock(log)[1:],
                         ["open inventory", "closed inventory", "open trader", "closed trader"])
        # the settings and the two numbers are sent every time the list asks, to the list that asked
        self.assertEqual([c for c in calls if c.startswith("call ")],
                         ["call ApseInventoryList 3 XsSetOptions(127,1)",
                          "call ApseInventoryList 3 XsSetPlayer(14,11)"] * 3)

    def test_a_screen_made_of_two_lists_is_open_while_either_is_active(self):
        # at a trader the cursor moves from one list to the other: the second becomes active,
        # then the first goes idle. The trader screen never closed.
        log, _calls = self.run_script(after="""
            list("player:trader", 1)
            list("player:trader", 2) list("idle:trader", 1)
            list("player:trader", 1) list("idle:trader", 2)
            list("idle:trader", 2)
            list("idle:trader", 1)
        """)
        self.assertEqual(self.no_clock(log)[1:], ["open trader", "closed trader"])

    def test_the_old_message_without_a_screen_name_still_works(self):
        log, calls = self.run_script(after='list("player")')
        self.assertEqual(self.no_clock(log)[1:], ["open inventory"])
        self.assertIn("call ApseInventoryList 3 XsSetPlayer(14,11)", calls)

    def test_a_stat_the_game_will_not_give_hides_nothing(self):
        _log, calls = self.run_script(before="LEVELS = {}", after='list("player:inventory")')
        self.assertIn("call ApseInventoryList 3 XsSetPlayer(999,999)", calls)

    def test_the_chest_screen(self):
        log, _calls = self.run_script(after="""
            chest("OnOpened") chest("OnOpened") chest("OnFocusChanged") chest("OnClosed") chest("OnClosed")
        """)
        self.assertEqual(self.no_clock(log)[1:], ["open chest", "closed chest"])

    def test_lines_from_the_screen_go_to_the_log_with_the_time(self):
        log, _calls = self.run_script(after='list("log:plan goal 2: 3 changes") list("log:")')
        self.assertEqual(self.no_clock(log)[1:], ["plan goal 2: 3 changes", ""])

    def test_the_games_totals_are_logged_and_sent_as_whole_numbers(self):
        log, calls = self.run_script(after='list("stats:before goal 1") list("stats:after goal 1")')
        self.assertEqual(self.no_clock(log)[1:],
                         ["game before goal 1: charisma=12.35 con=-0.2500 vib=0.1000 noi=0.4567",
                          "game after goal 1: charisma=12.35 con=-0.2500 vib=0.1000 noi=0.4567"])
        self.assertEqual([c for c in calls if "XsSetStats" in c],
                         ["call ApseInventoryList 3 XsSetStats(1,1235,-2500,1000,4567)",
                          "call ApseInventoryList 3 XsSetStats(2,1235,-2500,1000,4567)"])

    def test_totals_with_one_missing_are_logged_but_not_sent(self):
        log, calls = self.run_script(before="DERIVED.noi = nil", after='list("stats:before goal 1")')
        self.assertEqual(self.no_clock(log)[1:], ["game before goal 1: charisma=12.35 con=-0.2500 vib=0.1000"])
        self.assertEqual([c for c in calls if "XsSetStats" in c], [])

    def test_the_outfit_switch_is_asked_of_the_character_panel(self):
        log, calls = self.run_script(after='list("outfitnext")')
        self.assertEqual(self.no_clock(log)[1:], ["outfit: asking the character panel for the next one"])
        self.assertIn("call ApseCharacter -1 XsOutfitNext()", calls)

    def test_an_error_inside_the_script_is_written_down_and_goes_no_further(self):
        log, _calls = self.run_script(after="""
            BREAK.XsSetPlayer = true
            list("player:inventory")
            BREAK.XsEquip = true
            InventoryColumns.Equip(2)
            list("log:still alive")
        """)
        lines = self.no_clock(log)[1:]
        self.assertEqual(lines[0], "open inventory")
        self.assertRegex(lines[1], r"^ERROR in OnXsEvent: .*boom in XsSetPlayer$")
        self.assertRegex(lines[2], r"^ERROR in Equip: .*boom in XsEquip$")
        self.assertEqual(lines[3], "still alive")

    def test_messages_that_are_not_text_are_ignored(self):
        log, calls = self.run_script(after="""
            InventoryColumns:OnXsEvent("ApseInventoryList", 3, "OnXsEvent", nil)
            InventoryColumns:OnXsEvent("ApseInventoryList", 3, "OnXsEvent", {})
            InventoryColumns:OnXsEvent("ApseInventoryList", 3, "OnXsEvent", { [0] = 7 })
            InventoryColumns:OnXsEvent("ApseInventoryList", 3, "OnXsEvent", { "player:inventory" })
            list("something new")
        """)
        self.assertEqual(self.no_clock(log)[1:], ["open inventory"])
        self.assertEqual([c for c in calls if c.startswith("call ")],
                         ["call ApseInventoryList 3 XsSetOptions(127,1)",
                          "call ApseInventoryList 3 XsSetPlayer(14,11)"])

    def test_equip_passes_the_goal_to_the_list(self):
        _log, calls = self.run_script(after="InventoryColumns.Equip(9)")
        self.assertIn("call ApseInventoryList -1 XsEquip(9)", calls)

    def test_the_time_comes_from_the_games_own_clock(self):
        # the real game: no os.date at all, and a call to it is an error
        for before in ("", "os.date = nil", 'os.date = function() error("no") end', "os = nil"):
            log, _calls = self.run_script(before=before, after='list("player:inventory")')
            self.assertEqual(log, ["07:05:09 loaded 9.9.9", "07:05:09 open inventory"], before)

    def test_without_the_games_clock_the_time_comes_from_lua(self):
        for before in ("System.GetLocalOSTime = nil", 'System.GetLocalOSTime = function() error("no") end',
                       "System.GetLocalOSTime = function() return 5 end",
                       'System.GetLocalOSTime = function() return { hour = "7" } end'):
            log, _calls = self.run_script(before=before)
            self.assertEqual(self.no_clock(log), ["loaded 9.9.9"], before)

    def test_a_game_without_a_clock_still_gets_every_line_and_says_so_once(self):
        for before in ("os.date = nil", "os = nil", 'os.date = function() return 5 end',
                       'os.date = function() error("no") end'):
            log, _calls = self.run_script(before="System.GetLocalOSTime = nil " + before,
                                          after='list("player:inventory") chest("OnOpened")')
            self.assertEqual(log, ["loaded 9.9.9 (no clock: these lines carry no time)",
                                   "open inventory", "open chest"], before)

    def test_no_chest_listener_is_an_error_line_and_everything_else_still_loads(self):
        log, calls = self.run_script(before='BREAK["listen ItemTransfer"] = true', after='list("player:inventory")')
        lines = self.no_clock(log)
        self.assertEqual(len(lines), 4)
        self.assertRegex(lines[0], r"^ERROR in Init: no listener for the chest screen's OnOpened: .*boom")
        self.assertRegex(lines[1], r"^ERROR in Init: no listener for the chest screen's OnClosed: .*boom")
        self.assertEqual(lines[2:], ["loaded 9.9.9", "open inventory"])
        self.assertIn("listen ApseInventoryList -1 OnXsEvent -> OnXsEvent", calls)
        self.assertEqual(len([c for c in calls if c.startswith("exec bind ")]), 5)

    def test_keys_that_could_not_be_set_up_are_named(self):
        log, _calls = self.run_script(before="BREAK.ExecuteCommand = true")
        self.assertEqual(self.no_clock(log), ["ERROR in Init: these keys were not set up: f6 f7 f8 f9 f10",
                                              "loaded 9.9.9"])

    # ---- the settings: which columns show, and the buttons -------------------------------------

    def sent(self, calls):
        """The settings as the screens were told them, in order: "<screen> <id> <columns>,<buttons>"."""
        out = []
        for c in calls:
            m = re.match(r"call (\w+) (-?\d+) XsSetOptions\((\d+),(\d+)\)$", c)
            if m:
                out.append(f"{m.group(1)} {m.group(2)} {m.group(3)},{m.group(4)}")
        return out

    def test_with_no_settings_file_every_column_and_the_buttons_show(self):
        log, calls = self.run_script(after='list("player:inventory") chest("OnOpened")')
        self.assertIn("command xs_columns = InventoryColumns.SetColumns(%line)", calls)
        self.assertIn("command xs_buttons = InventoryColumns.SetButtons(%line)", calls)
        self.assertIn("exec exec inventory_columns.cfg", calls)
        self.assertEqual(self.no_clock(log), ["loaded 9.9.9", "open inventory", "open chest"])
        self.assertEqual(self.sent(calls), ["ApseInventoryList 3 127,1", "ItemTransfer 0 127,1"])

    def test_the_settings_file_is_read_at_start_and_both_screens_are_told_when_they_open(self):
        log, calls = self.run_script(
            before='FILES["inventory_columns.cfg"] = { "xs_columns charisma noise", "xs_buttons off" }',
            after='list("player:inventory") chest("OnOpened")')
        lines = self.no_clock(log)
        self.assertEqual(lines[:4], ["loaded 9.9.9", "columns: charisma noise", "buttons: off",
                                     "settings: columns charisma noise, buttons off"])
        # charisma is column 0 and noise column 3: 1 + 8
        self.assertEqual(self.sent(calls)[-2:], ["ApseInventoryList 3 9,0", "ItemTransfer 0 9,0"])

    def test_each_list_of_a_trader_screen_gets_the_settings_when_the_game_fills_it(self):
        # both lists ask before either is the active one; neither waits for the cursor
        log, calls = self.run_script(after="""
            console("xs_columns noise")
            OUT = {}
            list("options", 1) list("options", 2)
            list("player:trader", 1)
        """)
        self.assertEqual(self.sent(calls), ["ApseInventoryList 1 8,1", "ApseInventoryList 2 8,1",
                                            "ApseInventoryList 1 8,1"])
        self.assertEqual(self.no_clock(log), ["open trader"])

    def test_each_column_has_its_own_bit(self):
        names = ["charisma", "conspicuousness", "visibility", "noise", "stab", "slash", "blunt"]
        typed = " ".join(f'console("xs_columns {n}")' for n in names)
        _log, calls = self.run_script(after=typed)
        self.assertEqual([s for s in self.sent(calls) if s.startswith("ApseInventoryList")],
                         [f"ApseInventoryList -1 {2 ** i},1" for i in range(7)])

    def test_typing_a_setting_tells_both_screens_at_once(self):
        log, calls = self.run_script(after="""
            console("xs_columns none")
            console("xs_columns Charisma, charisma  STAB")
            console("xs_columns all")
            console("xs_buttons off")
            console("xs_buttons ON")
        """)
        self.assertEqual(self.no_clock(log)[1:], ["columns: none", "columns: charisma stab", "columns: all",
                                                  "buttons: off", "buttons: on"])
        self.assertEqual(self.sent(calls), [
            "ApseInventoryList -1 0,1", "ItemTransfer -1 0,1",
            "ApseInventoryList -1 17,1", "ItemTransfer -1 17,1",
            "ApseInventoryList -1 127,1", "ItemTransfer -1 127,1",
            "ApseInventoryList -1 127,0", "ItemTransfer -1 127,0",
            "ApseInventoryList -1 127,1", "ItemTransfer -1 127,1"])

    def test_a_setting_with_nothing_after_it_says_what_is_set_and_changes_nothing(self):
        log, calls = self.run_script(after='console("xs_columns charisma") console("xs_columns") console("xs_buttons")')
        self.assertEqual(self.no_clock(log)[1:], ["columns: charisma", "columns: charisma", "buttons: on"])
        self.assertEqual(len(self.sent(calls)), 2)

    def test_a_word_the_setting_does_not_know_changes_nothing(self):
        log, calls = self.run_script(after="""
            console("xs_columns charisma")
            console("xs_columns charisma armour")
            console("xs_buttons maybe")
            list("player:inventory")
        """)
        lines = self.no_clock(log)[1:]
        self.assertEqual(lines[0], "columns: charisma")
        self.assertRegex(lines[1], r'^columns: "armour" is not one of: all none charisma .* blunt\. Nothing changed\.$')
        self.assertEqual(lines[2], 'buttons: "maybe" is not on or off. Nothing changed.')
        self.assertEqual(self.sent(calls)[-1], "ApseInventoryList 3 1,1")
        self.assertFalse([line for line in lines if "ERROR" in line])

    def test_a_screen_that_will_not_take_the_settings_is_not_an_error(self):
        # another mod's copy of the screen file has no such function
        log, calls = self.run_script(after="""
            BREAK.XsSetOptions = true
            console("xs_columns none")
            list("player:inventory")
            chest("OnOpened")
        """)
        self.assertEqual(self.no_clock(log)[1:], ["columns: none", "open inventory", "open chest"])
        self.assertIn("call ApseInventoryList 3 XsSetPlayer(14,11)", calls)

    def test_settings_commands_that_cannot_be_made_are_an_error_line(self):
        log, _calls = self.run_script(before="BREAK.AddCCommand = true")
        lines = self.no_clock(log)
        self.assertIn("ERROR in Init: the settings commands were not set up", lines)

    def test_the_log_reader_understands_what_the_script_writes(self):
        log, _calls = self.run_script(after="""
            list("player:inventory")
            list("log:start goal 2 outfit 0")
            list("log:done goal 2: 1 changed")
            list("idle:inventory")
            chest("OnOpened")
            BREAK.XsEquip = true
            InventoryColumns.Equip(1)
        """)
        text = ("Log Started at 2026-12-23  20:49:32\n"
                + "".join("[InventoryColumns] " + line + "\n" for line in log))
        state = cr.mod_state(cr.parse_log(text))
        self.assertTrue(state["loaded"])
        self.assertEqual(state["version"], "9.9.9")
        self.assertEqual(state["screens"], ["chest"])
        self.assertIsNone(state["job"])
        self.assertEqual(state["runs"], 1)
        self.assertEqual(len(state["errors"]), 1)
        self.assertIn("ERROR in Equip", state["errors"][0]["text"])


if __name__ == "__main__":
    unittest.main()
