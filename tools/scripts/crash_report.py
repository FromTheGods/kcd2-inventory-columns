"""Read a game log and say how the session ended and what Inventory Columns was doing.

The game writes one log per run: kcd.log in the game folder, moved to logbackups/ when the next
run starts. After a crash the game also keeps a copy in BugSplatAttachments/. This tool reads one
and prints, in plain words:

  - how the run ended: a normal quit, a crash with the game's own error text, or a log that just
    stops (a freeze, the game was killed, or it is still running)
  - the game build, the mods that were on, how many saves were loaded and written
  - what this mod logged last, when, and whether an auto equip run was under way
  - with a crash dump or a crash report beside it: where in the game it died, and whether that
    place is one already seen (KNOWN below)

    python -I tools/scripts/crash_report.py <kcd.log>
    python -I tools/scripts/crash_report.py <kcd.log> --dump <crash.dmp>
    python -I tools/scripts/crash_report.py <kcd.log> --report <the crash report .xml or .log>
    python -I tools/scripts/crash_report.py --scan <a folder of logs>

Where the files are. The log: kcd.log in the game folder, older ones in logbackups/ beside it.
The dump: the game's crash reporter names it in %LOCALAPPDATA%/Temp/bugsplat_*.log. Give that path
as it is printed, colon and all (the colon in the game's name makes Windows store the dump as a
hidden part of an empty file called "Kingdom Come"; Python opens it by that path all the same).

Nothing here needs the game, and nothing is sent anywhere. A log is the player's own: do not
commit one. docs/NOTES.md, "Reading a crash", has what was learned with this tool.
"""
import argparse
import os
import re
import struct
import sys

TAG = "[InventoryColumns]"
GAME_MODULE = "whgame.dll"
# The crash reporter prints an address inside a module as "WHGame!00713aca": the distance from
# the start of the module's code, which is 0x1000 after the start of the module. Seen on a
# Windows library, where both numbers were known (2026-12-23).
REPORTER_OFFSET = 0x1000

# Places in the game's code where a crash has been seen, by game build ("description" at the top
# of the log). start and end are distances from the start of the game's module; a crash address
# inside the range is the same place. These are addresses, read from two players' crash dumps.
KNOWN = {
    "release_1_5_1308617_856": (
        (0x715EF0, 0x715F58, "script table freed twice",
         "The game's script engine let go of a table it had already let go of. Seen 2026-12-23 "
         "with the chest screen open."),
        (0x714A70, 0x714C61, "script function called after it was freed",
         "The game's script engine started a script function that was no longer there. "
         "Seen 2026-12-21."),
    ),
}


# ---------------------------------------------------------------- the log

def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", errors="replace")


def clock_seconds(text):
    h, m, s = (int(x) for x in text.split(":"))
    return h * 3600 + m * 60 + s


def gap_seconds(earlier, later):
    """Seconds from one clock time to a later one; a run can cross midnight once."""
    d = clock_seconds(later) - clock_seconds(earlier)
    return d if d >= 0 else d + 24 * 3600


def parse_log(text):
    lines = text.splitlines()
    log = {
        "lines": len(lines), "started": None, "build": None, "version": None, "store": None,
        "mods": [], "mod_ids": [], "mod_order": None, "loads": 0, "saves": 0, "gpu_timeouts": 0,
        "ending": "stops", "quit": None, "error": None, "error_line": None, "crash_time": None,
        "memory": None, "memory_at_crash": False, "page_file_free_mb": None, "clock_marks": [], "ours": [], "last": "",
    }
    for n, line in enumerate(lines, 1):
        if line.strip():
            log["last"] = line.strip()
        if line.startswith(TAG):
            body = line[len(TAG):].strip()
            m = re.match(r"(\d\d:\d\d:\d\d) (.*)", body)
            log["ours"].append({"line": n, "time": m.group(1) if m else None,
                                "text": m.group(2) if m else body})
            continue
        m = re.match(r"Log Started at (\d{4}-\d\d-\d\d)\s+(\d\d:\d\d:\d\d)", line)
        if m:
            log["started"] = (m.group(1), m.group(2))
            log["clock_marks"].append((n, m.group(2)))
            continue
        m = re.match(r"Timestamp: (\d\d:\d\d:\d\d)", line)
        if m:
            log["clock_marks"].append((n, m.group(1)))
            continue
        m = re.match(r"\* description: (\S+)", line)
        if m and log["build"] is None:
            log["build"] = m.group(1)
            continue
        m = re.match(r"Displayed build info:\s*(\S+)", line)
        if m:
            log["version"] = m.group(1)
            continue
        if line.startswith("Executable:"):
            low = line.lower()
            log["store"] = ("Steam" if "steamapps" in low else "Game Pass" if "xboxgames" in low
                            else "Epic" if "epic games" in low else "GOG" if "gog" in low else None)
            continue
        m = re.match(r"\[Mod\] '(.*)' (supports game version|is not limited to any game version)"
                     r".*it will be enabled", line)
        if m:
            log["mods"].append(re.split(r"[\\/]", m.group(1).rstrip("\\/"))[-1])
            continue
        m = re.match(r"Loading lua init script for mod (\S+)", line)
        if m:
            # printed for every mod that is on, script or not, with the mod's own id (the folder
            # of a Steam Workshop mod is only a number)
            log["mod_ids"].append(m.group(1))
            continue
        if line.startswith("[Mod]") and "mod_order.txt" in line:
            log["mod_order"] = "not found" not in line
            continue
        if line.startswith("Loading saved game "):
            log["loads"] += 1
        elif line.startswith("SaveEntities:"):
            log["saves"] += 1
        elif "TIMED OUT" in line:
            log["gpu_timeouts"] += 1
        elif line.startswith("CSystem::Quit invoked"):
            if log["ending"] != "error":   # a quit line after the error block is the game giving up
                log["ending"] = "quit"
            m = re.search(r"reason: (.*?), exit code: (-?\d+)", line)
            log["quit"] = (m.group(1), int(m.group(2))) if m else (line, None)
        elif line.strip() == "*ERROR" and log["error"] is None:
            log["ending"] = "error"
            log["error_line"] = n
            said = [x.strip() for x in lines[n + 1:n + 4] if x.strip() and not x.startswith("====")]
            log["error"] = dedupe(said[0]) if said else ""
        else:
            # The game writes its system details twice: when it starts, and again under the
            # error when it crashes. Only the second is the time of the crash.
            m = re.match(r"Local time is (\d\d:\d\d:\d\d)", line)
            if m and log["error_line"]:
                log["crash_time"] = m.group(1)
            m = re.search(r"(\d+)MB available page file", line)
            if m:
                log["page_file_free_mb"] = int(m.group(1))
                log["memory_at_crash"] = bool(log["error_line"])
                used = re.search(r"(\d+) percent of memory in use", line)
                log["memory"] = int(used.group(1)) if used else None
    return log


def dedupe(text):
    """The game prints its error text twice on one line; say it once."""
    half = len(text) // 2
    return text[:half] if half and len(text) % 2 == 0 and text[:half] == text[half:] else text


def mod_state(log):
    """What this mod was doing, from its own lines."""
    state = {"loaded": False, "version": None, "screens": [], "job": None, "last": None,
             "errors": [], "runs": 0}
    for entry in log["ours"]:
        text = entry["text"]
        state["last"] = entry
        m = re.match(r"loaded(?: (\S+))?", text)
        if m:
            state["loaded"] = True
            state["version"] = m.group(1)
        m = re.match(r"open (\S+)", text)
        if m and m.group(1) not in state["screens"]:
            state["screens"].append(m.group(1))
        m = re.match(r"closed (\S+)", text)
        if m and m.group(1) in state["screens"]:
            state["screens"].remove(m.group(1))
        m = re.match(r"(?:start|plan) goal (\d+)", text)
        if m:
            if state["job"] is None:
                state["runs"] += 1
            state["job"] = int(m.group(1))
        elif text.startswith("done goal"):
            state["job"] = None
        if text.startswith("ERROR"):
            state["errors"].append(entry)
    return state


def last_clock(log, before_line):
    """The latest clock time written at or before a line: (line, time), or None."""
    best = None
    for n, t in log["clock_marks"]:
        if n <= before_line:
            best = (n, t)
    for entry in log["ours"]:
        if entry["time"] and entry["line"] <= before_line and (best is None or entry["line"] > best[0]):
            best = (entry["line"], entry["time"])
    return best


# ---------------------------------------------------------------- the crash dump

def parse_dump(data):
    """The few facts wanted from a Windows minidump: where it died and what was on that stack."""
    if data[:4] != b"MDMP":
        raise ValueError("not a crash dump (it does not start with MDMP)")
    count, table = struct.unpack_from("<II", data, 8)
    streams = {}
    for i in range(count):
        kind, size, at = struct.unpack_from("<III", data, table + 12 * i)
        streams.setdefault(kind, (size, at))
    modules = []
    if 4 in streams:
        at = streams[4][1]
        (n,) = struct.unpack_from("<I", data, at)
        for i in range(n):
            base, size, _sum, stamp, name_at = struct.unpack_from("<QIIII", data, at + 4 + 108 * i)
            (chars,) = struct.unpack_from("<I", data, name_at)
            name = data[name_at + 4:name_at + 4 + chars].decode("utf-16-le", errors="replace")
            modules.append({"name": re.split(r"[\\/]", name)[-1], "base": base, "size": size, "stamp": stamp})
    dump = {"modules": modules, "code": None, "address": None, "thread": None, "stack": []}
    if 6 not in streams:
        return dump
    at = streams[6][1]
    thread_id, _pad, code, _flags, _rec, address = struct.unpack_from("<IIIIQQ", data, at)
    ctx_size, ctx_at = struct.unpack_from("<II", data, at + 8 + 152)
    dump.update(code=code, address=address, thread=thread_id)
    if 5 in streams and ctx_size >= 0x100:
        # The stack as it stood at the crash is one of the dump's memory ranges: the one the
        # crash record's stack pointer is in. (The thread list has that thread's stack too, but
        # as it stood later, inside the crash reporter.)
        (rsp,) = struct.unpack_from("<Q", data, ctx_at + 0x98)
        at = streams[5][1]
        (n,) = struct.unpack_from("<I", data, at)
        for i in range(n):
            start, size, mem_at = struct.unpack_from("<QII", data, at + 4 + 16 * i)
            if not start <= rsp < start + size:
                continue
            for off in range((rsp - start) & ~7, size - 7, 8):
                (value,) = struct.unpack_from("<Q", data, mem_at + off)
                where = locate(modules, value)
                if where and where[0].lower() == GAME_MODULE:
                    dump["stack"].append(where)
            break
    return dump


def locate(modules, address):
    for m in modules:
        if m["base"] <= address < m["base"] + m["size"]:
            return (m["name"], address - m["base"])
    return None


def parse_report(text):
    """The address a crash report names, as (module file name, distance from the module's start)."""
    m = re.search(r"MFA>?:?\s*([A-Za-z0-9_.]+)!([0-9a-fA-F]{6,16})", text)
    if not m:
        return None
    name = m.group(1)
    return (name if "." in name else name + ".dll", int(m.group(2), 16) + REPORTER_OFFSET)


def known_place(build, places):
    """The first known crash place any of these (module, distance) pairs falls in."""
    for name, distance in places:
        if name.lower() != GAME_MODULE:
            continue
        for start, end, title, detail in KNOWN.get(build, ()):
            if start <= distance < end:
                return (title, detail, distance)
    return None


# ---------------------------------------------------------------- the report

def ending_words(log):
    if log["ending"] == "quit":
        reason, code = log["quit"]
        return f"quit normally ({reason}, exit code {code})"
    if log["ending"] == "error":
        return "CRASHED, with the game's own error: " + (log["error"] or "(no text)")
    if log["gpu_timeouts"]:
        return (f"the log just stops, after {log['gpu_timeouts']} graphics card timeouts: "
                "a freeze, most likely the graphics card or its driver")
    return ("the log just stops: a freeze, a crash with no error text, the game was killed, "
            "or it is still running")


def describe(log, dump=None, reported=None):
    out = []
    say = out.append
    state = mod_state(log)
    started = " ".join(log["started"]) if log["started"] else "not in the log"
    say(f"Started:  {started}")
    say(f"Game:     {log['version'] or '?'}  build {log['build'] or '?'}  {log['store'] or ''}".rstrip())
    say(f"Ended:    {ending_words(log)}")
    if log["crash_time"]:
        say(f"          at {log['crash_time']}" + (
            f", {gap_seconds(log['started'][1], log['crash_time']) // 60} minutes in" if log["started"] else ""))
    if log["page_file_free_mb"] is not None:
        tight = log["page_file_free_mb"] < 2048
        when = "at the crash" if log["memory_at_crash"] else "when the game started"
        used = f"{log['memory']}% in use, " if log["memory"] is not None else ""
        say(f"Memory:   {when}: {used}{log['page_file_free_mb']} MB of page file left"
            + ("  <- nearly out; this alone can crash a game" if tight else ""))
    order = {True: "a mod_order.txt is in use", False: "no mod_order.txt", None: "mod_order.txt not mentioned"}
    names = log["mod_ids"] if len(log["mod_ids"]) >= len(log["mods"]) else log["mods"]
    say(f"Mods:     {len(names)} on ({order[log['mod_order']]}): {', '.join(names) or 'none'}")
    say(f"Saves:    {log['loads']} loaded, {log['saves']} written")
    say("")
    if not state["loaded"]:
        say("Inventory Columns: no 'loaded' line. The mod was not running in this session.")
    else:
        say(f"Inventory Columns: loaded{(' ' + state['version']) if state['version'] else ''}, "
            f"{len(log['ours'])} lines, {state['runs']} auto equip runs")
        end_line = log["error_line"] or log["lines"]
        last = state["last"]
        say(f"  last line (log line {last['line']}, {end_line - last['line']} lines before the end)"
            + (f" at {last['time']}" if last["time"] else "") + f": {last['text'][:110]}")
        if last["time"] and log["crash_time"]:
            say(f"  that was {gap_seconds(last['time'], log['crash_time'])} seconds before the crash")
        elif not last["time"]:
            near = last_clock(log, last["line"])
            say("  this version of the mod writes no clock times"
                + (f"; the nearest time before it in the log is {near[1]}" if near else ""))
        say("  screen open at the end: " + (", ".join(state["screens"]) or "none of ours, or not known"))
        say("  auto equip at the end: " + ("RUNNING, goal " + str(state["job"]) if state["job"] is not None
                                            else "not running"))
        for entry in state["errors"][-5:]:
            say(f"  the mod caught an error of its own (log line {entry['line']}): {entry['text'][:150]}")
    places = []
    if dump is not None:
        say("")
        if dump["code"] is None:
            say("Dump:     no crash record in it")
        else:
            where = locate(dump["modules"], dump["address"])
            spot = f"{where[0]}+0x{where[1]:x}" if where else f"0x{dump['address']:x}"
            say(f"Dump:     exception 0x{dump['code']:x} at {spot}, thread {dump['thread']}")
            if where:
                places.append(where)
            places.extend(dump["stack"])
            shown = ", ".join(f"0x{d:x}" for _n, d in dump["stack"][:12])
            say(f"          game addresses on that thread's stack (rough, newest first): {shown or 'none'}")
    if reported is not None:
        say("")
        say(f"Report:   crash at {reported[0]}+0x{reported[1]:x}")
        places.append(reported)
    if places:
        hit = known_place(log["build"], places)
        if hit:
            say(f"Known:    YES, '{hit[0]}' (game address 0x{hit[2]:x}). {hit[1]}")
        elif log["build"] in KNOWN:
            say("Known:    no, this place has not been seen before on this build")
        else:
            say("Known:    cannot tell, no crash has been recorded for this game build")
    return out


def scan(folder):
    out = []
    counts = {"quit": 0, "error": 0, "stops": 0}
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".log"))
    for name in names:
        log = parse_log(read_text(os.path.join(folder, name)))
        counts[log["ending"]] += 1
        if log["ending"] != "quit":
            out.append(f"{name}: {ending_words(log)}")
    out.append(f"{len(names)} logs: {counts['quit']} quit normally, {counts['error']} crashed with "
               f"an error, {counts['stops']} just stop")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Say how a game session ended, from its kcd.log.")
    ap.add_argument("log", nargs="?", help="a kcd.log")
    ap.add_argument("--dump", help="the crash dump (.dmp) from the same crash")
    ap.add_argument("--report", help="the crash reporter's .xml or .log from the same crash")
    ap.add_argument("--scan", metavar="FOLDER", help="sort every .log in a folder by how it ended")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.scan:
        print("\n".join(scan(args.scan)))
        return 0
    if not args.log:
        ap.error("give a kcd.log, or --scan with a folder")
    dump = None
    if args.dump:
        with open(args.dump, "rb") as f:
            dump = parse_dump(f.read())
    reported = parse_report(read_text(args.report)) if args.report else None
    print("\n".join(describe(parse_log(read_text(args.log)), dump, reported)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
