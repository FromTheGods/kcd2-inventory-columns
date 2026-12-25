"""Write patches/: how to turn each game file into our edited copy of it under src/.

Most files under src/ are the game's own decompiled scripts and XML with our edits added, so they
cannot be published as they are. This script writes, for each of them, a patch file that holds
only our added lines and the few game lines we removed or replaced. Someone with their own copy
of the game files rebuilds src/ from the patches with apply_patches.py.

Code that is wholly ours is not in those files at all. It lives in src/ours/ (tracked, edited
directly) and the game script holds one marker line per file, /*XS_OURS:<file>*/, which build.py
replaces with the file's text (see splice.py). So a patch holds the marker lines and the few
lines where the game's own functions call ours. Before writing anything this script checks that
src/ and src/ours/ fit together; see ours_problems().

Run:  python -I make_patches.py            (reads vanilla/ and src/, writes patches/)
      python -I make_patches.py --stats    (only count what the patch files on disk hold)

The patch format is written up at the top of apply_patches.py. In short: no context lines,
lines numbered from 1, the vanilla file's SHA-256 in the header, and lines compared without
their line endings (the game files end lines with CRLF, most edited files with LF), so the
rebuild is byte-identical and the patch stays small.

After writing, every patch is read back from disk and applied to the vanilla file in memory;
the script fails unless the result is byte-identical to the src/ file.
"""
import difflib
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME_VERSION = "1.5.6"       # keep in step with GAME_VERSION in build.py
DECOMPILER = "FFDec 26.6.0"  # the scripts under vanilla/as were exported with this version

# src file (relative to src/) -> the game file it was made from (relative to vanilla/).
# Scripts come from the FFDec export of Libs/UI/<Screen>.gfx, XML from Libs/UI/UIElements.
MAPPING = {
    "character/scripts/frame_1/DoAction.as": "as/ApseCharacter/scripts/frame_1/DoAction.as",
    "list/scripts/frame_1/DoAction.as": "as/ApseInventoryList/scripts/frame_1/DoAction.as",
    "transfer/scripts/frame_1/DoAction.as": "as/ItemTransfer/scripts/frame_1/DoAction.as",
    # The three shared classes are built into both list screens (see SHARED in build.py). Their
    # base is the ApseInventoryList copy; the ItemTransfer copy is listed in OTHER_COPIES.
    "shared/scripts/__Packages/InventoryData.as": "as/ApseInventoryList/scripts/__Packages/InventoryData.as",
    "shared/scripts/__Packages/InventoryItem.as": "as/ApseInventoryList/scripts/__Packages/InventoryItem.as",
    "shared/scripts/__Packages/ItemView.as": "as/ApseInventoryList/scripts/__Packages/ItemView.as",
    "uielements/ApseCharacter.xml": "uielements/ApseCharacter.xml",
    "uielements/ApseInventoryList.xml": "uielements/ApseInventoryList.xml",
    "uielements/ItemTransfer.xml": "uielements/ItemTransfer.xml",
    # The Engine Tweaks build (`build.py --engine-tweaks`): the three scripts that mod changes
    # too, with our lines put into its copies. Their base is that mod's own export, in vanilla/et/.
    "et/shared/scripts/__Packages/InventoryData.as": "et/as/ApseInventoryList/scripts/__Packages/InventoryData.as",
    "et/shared/scripts/__Packages/InventoryItem.as": "et/as/ApseInventoryList/scripts/__Packages/InventoryItem.as",
    "et/transfer/scripts/frame_1/DoAction.as": "et/as/ItemTransfer/scripts/frame_1/DoAction.as",
}
# Base files that are another mod's, not the game's. A checkout need not have them: with no
# vanilla/et/ folder these entries are left out of a run, and the main build does not use them.
OPTIONAL_BASE = "et/"
# Files of MAPPING whose patch a coming pull request brings. The checks let such a patch be
# missing, so the rule can reach main before the patch does (see "How a change gets in" in
# docs/NOTES.md). The pull request that brings the patch takes the name out again.
NOT_YET = (
    "et/shared/scripts/__Packages/InventoryData.as",
    "et/shared/scripts/__Packages/InventoryItem.as",
    "et/transfer/scripts/frame_1/DoAction.as",
)
# Other vanilla copies of the same class. Only reported (same bytes or not, and which copy the
# src file is closer to); the patch is always made against the copy named in MAPPING.
# InventoryData.as is NOT the same in the two screens: the ItemTransfer export has 8 more
# "var Name;" lines (the decompiler's guess at the member list, see same_code() in build.py).
OTHER_COPIES = {
    "shared/scripts/__Packages/InventoryData.as": ["as/ItemTransfer/scripts/__Packages/InventoryData.as"],
    "shared/scripts/__Packages/InventoryItem.as": ["as/ItemTransfer/scripts/__Packages/InventoryItem.as"],
    "shared/scripts/__Packages/ItemView.as": ["as/ItemTransfer/scripts/__Packages/ItemView.as"],
}
# folders under src/ that are ours alone (lua, localization, ours) or generated (generated): no patch
NOT_PATCHED = ("lua", "localization", "generated", "ours")


def load(name):
    """Load a sibling script by path (python -I has no script dir). The patch reader and applier
    live in apply_patches.py, the marker lines for our own code in splice.py."""
    sys.dont_write_bytecode = True  # no __pycache__ beside the scripts
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ap = load("apply_patches")
sp = load("splice")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def opcodes(vlines, slines):
    return difflib.SequenceMatcher(None, vlines, slines, autojunk=False).get_opcodes()


def diff_size(vlines, slines):
    removed = added = 0
    for tag, i1, i2, j1, j2 in opcodes(vlines, slines):
        if tag != "equal":
            removed += i2 - i1
            added += j2 - j1
    return removed, added


def plain(line):
    """True if a line can be written into the patch as it is: UTF-8 text with no control bytes."""
    try:
        line.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return not any((b < 0x20 and b != 0x09) or b == 0x7F for b in line)


def body_line(sign, line):
    if plain(line):
        return sign + line
    return {b"-": b"<", b"+": b">"}[sign] + line.hex().encode("ascii")


def eol_fields(eols):
    """(default ending, [(first, last, ending)] for the runs of lines that differ from it)."""
    if not eols:
        return "lf", []
    default = max(("lf", "crlf", "cr", "none"), key=eols.count)
    runs, start = [], None
    for i, e in enumerate(eols + [default]):
        if start is not None and (e == default or e != eols[start]):
            runs.append((start + 1, i, eols[start]))
            start = None
        if start is None and e != default:
            start = i
    return default, runs


def make_patch(target, vanilla_rel, vanilla_data, src_data):
    _vbom, vlines, _veols = ap.split_lines(vanilla_data)
    sbom, slines, seols = ap.split_lines(src_data)
    default_eol, eol_runs = eol_fields(seols)
    head = [
        ap.MAGIC.decode(),
        f"# Kingdom Come: Deliverance II {GAME_VERSION}; scripts exported with {DECOMPILER}.",
        "# Lines we add to (+) and take out of (-) one game file. Format and use: tools/scripts/apply_patches.py",
        f"target: {target}",
        f"vanilla: {vanilla_rel}",
        f"vanilla-sha256: {ap.sha256(vanilla_data)}",
        f"vanilla-bytes: {len(vanilla_data)}",
        f"vanilla-lines: {len(vlines)}",
        f"result-sha256: {ap.sha256(src_data)}",
        f"result-bytes: {len(src_data)}",
        f"result-lines: {len(slines)}",
        f"result-bom: {'yes' if sbom else 'no'}",
        f"result-eol: {default_eol}",
    ]
    head += [f"eol-except: {first}-{last} {eol}" for first, last, eol in eol_runs]
    out = [ln.encode("utf-8") for ln in head] + [b"---"]
    for tag, i1, i2, j1, j2 in opcodes(vlines, slines):
        if tag == "equal":
            continue
        out.append(f"@ -{i1 + 1},{i2 - i1} +{j1 + 1},{j2 - j1}".encode("ascii"))
        out += [body_line(b"-", ln) for ln in vlines[i1:i2]]
        out += [body_line(b"+", ln) for ln in slines[j1:j2]]
    return b"\n".join(out) + b"\n"


def src_files(src_dir):
    """Every file under src/ that needs a patch, as "/" paths relative to src/."""
    found = []
    for d, _dirs, names in os.walk(src_dir):
        for n in names:
            rel = os.path.relpath(os.path.join(d, n), src_dir).replace(os.sep, "/")
            if rel.split("/")[0] not in NOT_PATCHED:
                found.append(rel)
    return sorted(found)


def ours_problems(src_dir):
    """What does not fit between the game scripts under src/ and our own files under src/ours/.

    Every file under src/ours/ must be asked for by exactly one marker line in a game script, and
    every marker must name a file that is there. A game script must not also hold a function that
    one of our files defines: that happens when a built (spliced) script is copied back into
    src/, and would put our code into a patch again, twice over in the build.
    """
    problems = []
    ours_dir = os.path.join(src_dir, sp.OURS_DIR)
    ours = {}
    for d, _dirs, names in os.walk(ours_dir):
        for n in names:
            rel = os.path.relpath(os.path.join(d, n), ours_dir).replace(os.sep, "/")
            ours[rel] = read(os.path.join(d, n)).decode("utf-8", errors="replace")
    asked = {}
    for rel in sorted(MAPPING):
        path = os.path.join(src_dir, *rel.split("/"))
        if not rel.endswith(".as") or not os.path.isfile(path):
            continue
        text = read(path).decode("utf-8", errors="replace")
        # "exactly one" is per build: a script of the other mod's build stands in for one of the
        # main build's, and asks for the same file of ours
        other = rel.startswith(OPTIONAL_BASE)
        for line, name in sp.markers(text):
            if (other, name) in asked:
                problems.append(f"src/{rel}:{line}: src/ours/{name} is already asked for by src/{asked[(other, name)]}")
            elif name not in ours:
                problems.append(f"src/{rel}:{line}: the marker names src/ours/{name}, which does not exist")
            asked.setdefault((other, name), rel)
        here = set(sp.defined(text))
        for name, body in sorted(ours.items()):
            twice = sorted(here & set(sp.defined(body)))
            if twice:
                problems.append(f"src/{rel} defines {', '.join(twice)}, and so does src/ours/{name}. The game "
                                "script should hold only the marker line; was a built script copied back?")
    for name in sorted(set(ours) - {name for other, name in asked if not other}):
        problems.append(f"src/ours/{name}: no marker line in a game script asks for it, so it is never built in")
    return problems


def wanted(vanilla_dir, src_dir):
    """MAPPING without the other mod's files when this checkout has none of them."""
    name = OPTIONAL_BASE.rstrip("/")
    if os.path.isdir(os.path.join(vanilla_dir, name)) or os.path.isdir(os.path.join(src_dir, name)):
        return dict(MAPPING)
    return {rel: vrel for rel, vrel in MAPPING.items() if not vrel.startswith(OPTIONAL_BASE)}


def write_patches(vanilla_dir, src_dir, patches_dir):
    problems = ours_problems(src_dir)
    on_disk = src_files(src_dir)
    mapping = wanted(vanilla_dir, src_dir)
    if len(mapping) < len(MAPPING):
        print(f"note  no {OPTIONAL_BASE} folder under vanilla or src: "
              f"{len(MAPPING) - len(mapping)} patches of the other mod's build left as they are")
    for rel in on_disk:
        if rel not in MAPPING:
            problems.append(f"src/{rel} has no entry in MAPPING (which game file was it made from?)")
    for rel, vrel in mapping.items():
        if rel not in on_disk:
            problems.append(f"MAPPING names src/{rel}, which does not exist")
        if not os.path.isfile(os.path.join(vanilla_dir, *vrel.split("/"))):
            problems.append(f"vanilla file missing: {vrel}")
    if problems:
        for p in problems:
            print("ERROR:", p)
        return 1
    for rel, vrel in sorted(mapping.items()):
        vanilla_data = read(os.path.join(vanilla_dir, *vrel.split("/")))
        src_data = read(os.path.join(src_dir, *rel.split("/")))
        slines = ap.split_lines(src_data)[1]
        for other in OTHER_COPIES.get(rel, ()):
            other_data = read(os.path.join(vanilla_dir, *other.split("/")))
            if other_data == vanilla_data:
                print(f"note  {rel}: the copy {other} is byte-identical to {vrel}")
            else:
                mine = diff_size(ap.split_lines(vanilla_data)[1], slines)
                theirs = diff_size(ap.split_lines(other_data)[1], slines)
                print(f"note  {rel}: the copy {other} DIFFERS from {vrel}; "
                      f"src is -{mine[0]} +{mine[1]} lines from the mapped copy, "
                      f"-{theirs[0]} +{theirs[1]} from the other")
                if theirs[0] + theirs[1] < mine[0] + mine[1]:
                    print("ERROR: the other copy is closer to the src file; change MAPPING")
                    return 1
        data = make_patch(rel, vrel, vanilla_data, src_data)
        path = os.path.join(patches_dir, *(rel + ".patch").split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        # prove it: read the patch back from disk, apply it, compare with the src file
        try:
            rebuilt = ap.apply_patch(ap.parse_patch(read(path), rel + ".patch"), vanilla_data, rel + ".patch")
        except ap.PatchError as e:
            print("ERROR: the patch just written does not apply:", e)
            return 1
        if rebuilt != src_data:
            print(f"ERROR: {rel}: rebuilt file differs from the src file")
            return 1
        print(f"wrote patches/{rel}.patch  ({len(data)} bytes; rebuild checked, byte-identical)")
    stale = [p for p, _full in ap.find_patches(patches_dir) if p[:-len(".patch")] not in MAPPING]
    for p in stale:
        print(f"WARNING: patches/{p} is not in MAPPING (left over from an earlier layout?)")
    return 0


def stats(patches_dir):
    """Count what the patch files on disk hold: our lines, game lines, and the longest game runs."""
    rows, runs = [], []
    for rel, full in ap.find_patches(patches_dir):
        patch = ap.parse_patch(read(full), rel)
        added = sum(h["d"] for h in patch["hunks"])
        removed = sum(h["b"] for h in patch["hunks"])
        game_bytes = sum(len(ln) for h in patch["hunks"] for ln in h["removed"])
        rows.append((rel, len(patch["hunks"]), added, removed, game_bytes))
        runs += [(h["b"], rel, h["at"] + 1, h["a"]) for h in patch["hunks"] if h["b"]]
    width = max([len(r[0]) for r in rows] + [10])
    print(f"\n{'patch file':<{width}}  hunks  + ours  - game  game bytes")
    for rel, hunks, added, removed, game_bytes in rows:
        print(f"{rel:<{width}}  {hunks:5}  {added:6}  {removed:6}  {game_bytes:10}")
    print(f"{'TOTAL':<{width}}  {sum(r[1] for r in rows):5}  {sum(r[2] for r in rows):6}  "
          f"{sum(r[3] for r in rows):6}  {sum(r[4] for r in rows):10}")
    runs.sort(key=lambda r: (-r[0], r[1], r[2]))
    print(f"\nLongest runs of '-' (game) lines, {min(10, len(runs))} of {len(runs)}:")
    for length, rel, patch_line, vanilla_line in runs[:10]:
        print(f"  {length:3} lines  patches/{rel}:{patch_line}  (vanilla line {vanilla_line})")
    if not runs:
        print("  none")


def main(argv):
    if any(a not in ("--stats",) for a in argv):
        print(__doc__)
        return 2
    patches_dir = os.path.join(ROOT, "patches")
    if "--stats" not in argv:
        code = write_patches(os.path.join(ROOT, "vanilla"), os.path.join(ROOT, "src"), patches_dir)
        if code:
            return code
    stats(patches_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
