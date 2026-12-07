"""Our own ActionScript lives in files of its own, src/ours/, and is put into the game's scripts
when the mod is built.

The game's decompiled scripts cannot be published, so they are not tracked; only patch files are.
Code that is wholly ours does not need to hide in a patch. It sits in src/ours/ as plain .as
files, and the patched game script holds one marker line where each file belongs:

    /*XS_OURS:list/planner.as*/

build.py replaces the marker line with the file's text when it stages the scripts (splice()).
The patch for the game script then holds only the marker lines and the few lines where the
game's own functions call ours.

Two kinds of file:
    src/ours/<screen>/<name>.as          frame code: whole functions and "var" lines, spliced
                                         between two functions of a screen's main script
    src/ours/<folder>/<Class>.members.as class members (indented three spaces, as the decompiler
                                         writes them), spliced into the body of a game class

This module is loaded by path (build.py, make_patches.py, check_repo.py and the tests); it
imports nothing of ours and touches no file by itself.
"""
import re

OURS_DIR = "ours"            # the folder under src/
OURS_PREFIX = "src/ours/"    # the same, as git names it
# one path part: letters, digits and _ ; dots only inside a file name, never two in a row, so a
# marker cannot name anything outside src/ours/
MARKER = re.compile(r"[ \t]*/\*XS_OURS:((?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*\.as)\*/[ \t]*")
MEMBERS_END = ".members.as"

# What may stand at the top level of our files. Everything of ours is named Xs..., fc_xs...,
# g_Xs... (frame code) or Xs..., XS_..., X<Name> (class members); nothing of the game's is.
# A function line is its name and plain parameter names, nothing after the bracket; a variable
# line is one statement (no second ";").
FRAME_OK = re.compile(r"function (?:Xs|fc_xs)[A-Za-z0-9_]*\([A-Za-z0-9_, ]*\)|var g_Xs[A-Za-z0-9_]*(?: = [^;]*)?;"
                      r"|[{}]|//.*")
MEMBER_OK = re.compile(r"(?:static )?function Xs[A-Za-z0-9_]*\([A-Za-z0-9_, ]*\)"
                       r"|static var XS_[A-Za-z0-9_]*(?: = [^;]*)?;|var X[A-Za-z0-9_]*;|[{}]|//.*")
INDENT = "   "   # one level, as the decompiler writes it
MEMBER_COLUMN_0_OK = re.compile(r"/\*XS_DATA\*/|//.*")
DEFINES = re.compile(r"^(?:   )?(?:static )?function ([A-Za-z0-9_]+)\(", re.M)


class SpliceError(Exception):
    pass


def marker_path(line):
    """The src/ours file a line asks for ("list/planner.as"), or None if it is not a marker line."""
    m = MARKER.fullmatch(line.rstrip("\r\n"))
    return m.group(1) if m else None


def markers(text):
    """[(line number from 1, path)] for every marker line in a script."""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        path = marker_path(line)
        if path is not None:
            found.append((n, path))
    return found


def splice(text, load):
    """A script with every marker line replaced by the text of the file it names.

    load(path) returns that file's text. The spliced lines get the script's own line ending, so
    a script that ends its lines with CRLF stays that way. Returns (new text, [paths used]).
    """
    eol = "\r\n" if "\r\n" in text else "\n"
    out, used = [], []
    for line in text.splitlines(keepends=True):
        path = marker_path(line)
        if path is None:
            out.append(line)
            continue
        if path in used:
            raise SpliceError(f"{path} is asked for twice")
        used.append(path)
        body = load(path).replace("\r\n", "\n").rstrip("\n")
        if "/*XS_OURS:" in body:
            raise SpliceError(f"{path} holds a marker itself; a spliced file cannot splice another")
        out.append(body.replace("\n", eol) + (eol if line.endswith(("\n", "\r")) else ""))
    return "".join(out), used


def is_members(path):
    return path.endswith(MEMBERS_END)


def foreign_lines(path, text):
    """[(line number, line)] for top-level lines that are not one of ours by name.

    A tripwire, not a proof: it catches a game function or a loose statement pasted into
    src/ours/ by mistake. It is not a guard against someone who means harm: a variable line may
    still call anything, and whether the lines inside a function are our own writing only a
    person can tell. These files are code; review_pr.py says so when a pull request changes them.

    A line counts as "inside a function" only between that function's own { and } lines, and
    only when it is indented deeper than they are. A lone carriage return is refused: the
    compiler ends a line there, and this check would not.
    """
    found = []
    members = is_members(path)
    top = INDENT if members else ""          # where function and variable lines start
    inside = False
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if "\r" in line:
            found.append((n, line))
            continue
        if not line.strip():
            continue
        if members and line[0] not in " \t":
            ok = MEMBER_COLUMN_0_OK.fullmatch(line)          # the data marker, or a comment
        elif line.startswith(top) and line[len(top):len(top) + 1] not in ("", " ", "\t"):
            rest = line[len(top):]
            ok = (MEMBER_OK if members else FRAME_OK).fullmatch(rest)
            if ok and rest == "{":
                ok = not inside
                inside = True
            elif ok and rest == "}":
                ok = inside
                inside = False
            elif ok and inside and not rest.startswith("//"):
                ok = False                                     # a new function or variable inside one
        else:
            ok = inside and line.startswith(top + INDENT)    # a line of a function's body
        if not ok:
            found.append((n, line))
    return found


def defined(text):
    """The names of the functions a script or one of our files defines at its top level."""
    return DEFINES.findall(text.replace("\r\n", "\n"))
