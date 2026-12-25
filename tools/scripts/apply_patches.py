"""Rebuild the edited game scripts (the mod's src/ files) from your own copy of the game files.

The mod's screen scripts are the game's decompiled scripts with our edits added. The game's own
text is not ours to publish, so the repository holds only patch files: what to add to, and take
out of, each game file. This script puts the two together again.

The rebuilt scripts are not yet complete: where a file of our own code belongs they hold a marker
line, /*XS_OURS:<file>*/. Those files are in the repository as they are (src/ours/), and build.py
puts them in when it builds (see splice.py). This script neither reads nor writes src/ours/.

Run:  python -I apply_patches.py <vanilla dir> <patches dir> <out dir> [--force]

    <vanilla dir>  the game files, laid out as make_patches.py expects (see VANILLA LAYOUT below)
    <patches dir>  the repository's patches/ folder
    <out dir>      where the rebuilt files go; use the repository's src/ folder to build the mod

Nothing is written unless every patch applies cleanly. A file that already exists in <out dir>
with other content is left alone and reported as an error, unless --force is given.
Exit code 0 = all files rebuilt and verified, 1 = something did not match (a message says what).

VANILLA LAYOUT (game version and tools are named in each patch file's header)
    <vanilla dir>/as/<Screen>/scripts/...   scripts exported from Libs/UI/<Screen>.gfx with FFDec:
                                            ffdec -cli -format script:as -export script <dir> <gfx>
    <vanilla dir>/uielements/<Screen>.xml   Libs/UI/UIElements/<Screen>.xml, as it is in the game
The files must be byte-for-byte the ones the patches were made from: each patch records the
SHA-256 of its vanilla file, and a different game version or decompiler version will not match.

PATCH FILE FORMAT ("KCD2-LINE-PATCH 1")
    Our own simple line-number format. It is NOT a unified diff; `patch` and `git apply` cannot
    read it. It has no context lines, so the only game text in a patch is the lines we removed
    or replaced.

    The patch file is bytes; its own lines end with LF (a CR before the LF is ignored, so a Git
    checkout that turns LF into CRLF does no harm).

    Line 1:  KCD2-LINE-PATCH 1
    Header:  "key: value" lines and "#" comment lines, ended by a line holding only "---".
        target          path of the rebuilt file, relative to <out dir>, with "/"
        vanilla         path of the game file, relative to <vanilla dir>, with "/"
        vanilla-sha256  SHA-256 of the game file's bytes (checked before anything else)
        vanilla-bytes   its size, vanilla-lines: its number of lines
        result-sha256   SHA-256 of the rebuilt file's bytes (checked at the end)
        result-bytes    its size, result-lines: its number of lines
        result-bom      yes / no: the rebuilt file starts with a UTF-8 byte order mark
        result-eol      lf / crlf / cr / none: the line ending every rebuilt line gets ...
        eol-except      "<first>-<last> <ending>": ... except these rebuilt lines (may repeat).
                        "none" is a last line with no line ending.
    Body: hunks, in rising order of vanilla line number.
        @ -A,B +C,D     B vanilla lines, starting at vanilla line A, are taken out and D lines are
                        put in their place; they become lines C.. of the rebuilt file. Lines count
                        from 1. With B = 0 the new lines go in before vanilla line A (A = number
                        of vanilla lines + 1 means: at the end).
        -text           a vanilla line that is taken out (B of them, first). It must be equal to
                        the vanilla line at that place or the patch is refused.
        +text           a line that is put in (D of them, after the "-" lines).
        <hex  >hex      the same as -text and +text, with the line's bytes written as hex digits.
                        Used only for a line that is not plain UTF-8 text.
    What a "line" is: a file is cut after every LF, CRLF or lone CR. Lines are compared and stored
    without their line ending and without a leading UTF-8 byte order mark. Every vanilla line that
    is in no hunk is copied. The endings of the rebuilt lines come from result-eol / eol-except, the
    vanilla file's own endings are dropped. This is how a CRLF game file and an LF edited file
    give a small patch and still a byte-identical rebuild.
"""
import hashlib
import os
import re
import sys

MAGIC = b"KCD2-LINE-PATCH 1"
BOM = b"\xef\xbb\xbf"
EOL_BYTES = {"lf": b"\n", "crlf": b"\r\n", "cr": b"\r", "none": b""}
REQUIRED = ("target", "vanilla", "vanilla-sha256", "vanilla-bytes", "vanilla-lines",
            "result-sha256", "result-bytes", "result-lines", "result-bom", "result-eol")


class PatchError(Exception):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def split_lines(data):
    """bytes -> (has_bom, [line content without ending], [ending name per line])."""
    has_bom = data.startswith(BOM)
    if has_bom:
        data = data[len(BOM):]
    contents, eols = [], []
    for raw in data.splitlines(keepends=True):  # bytes: cuts after LF, CRLF and lone CR only
        if raw.endswith(b"\r\n"):
            contents.append(raw[:-2]); eols.append("crlf")
        elif raw.endswith(b"\n"):
            contents.append(raw[:-1]); eols.append("lf")
        elif raw.endswith(b"\r"):
            contents.append(raw[:-1]); eols.append("cr")
        else:
            contents.append(raw); eols.append("none")
    return has_bom, contents, eols


def join_lines(has_bom, contents, eols):
    return (BOM if has_bom else b"") + b"".join(c + EOL_BYTES[e] for c, e in zip(contents, eols))


def safe_rel(path, what):
    """A relative "/" path from a patch header, checked so it cannot point outside its folder."""
    parts = path.split("/")
    if (not path or path.startswith("/") or "\\" in path or ":" in path
            or any(p in ("", ".", "..") for p in parts)):
        raise PatchError(f"{what} path is not a plain relative path: {path!r}")
    return os.path.join(*parts)


def parse_patch(data, name):
    """Patch file bytes -> dict(header fields, eol_except=[(first, last, eol)], hunks=[...]).

    A hunk is dict(a, b, c, d, removed=[bytes], added=[bytes], at=patch line number of the "@").
    """
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    lines = [ln[:-1] if ln.endswith(b"\r") else ln for ln in lines]
    if not lines or lines[0] != MAGIC:
        raise PatchError(f"{name}: line 1 is not {MAGIC.decode()!r}; not a patch file of this format")
    head, eol_except, n = {}, [], 1
    for n in range(1, len(lines) + 1):
        if n == len(lines):
            raise PatchError(f"{name}: header has no closing '---' line")
        ln = lines[n]
        if ln == b"---":
            break
        if ln.startswith(b"#") or not ln.strip():
            continue
        try:
            key, value = ln.decode("utf-8").split(": ", 1)
        except (UnicodeDecodeError, ValueError):
            raise PatchError(f"{name}:{n + 1}: header line is not 'key: value'") from None
        if key == "eol-except":
            m = re.fullmatch(r"(\d+)-(\d+) (lf|crlf|cr|none)", value)
            if not m:
                raise PatchError(f"{name}:{n + 1}: bad eol-except line")
            eol_except.append((int(m.group(1)), int(m.group(2)), m.group(3)))
        else:
            head[key] = value
    missing = [k for k in REQUIRED if k not in head]
    if missing:
        raise PatchError(f"{name}: header fields missing: {', '.join(missing)}")
    for k in ("vanilla-bytes", "vanilla-lines", "result-bytes", "result-lines"):
        if not head[k].isdigit():
            raise PatchError(f"{name}: header field {k} is not a number")
        head[k] = int(head[k])
    if head["result-bom"] not in ("yes", "no") or head["result-eol"] not in EOL_BYTES:
        raise PatchError(f"{name}: bad result-bom or result-eol value")
    hunks, cur = [], None
    for i in range(n + 1, len(lines)):
        ln, where = lines[i], f"{name}:{i + 1}"
        kind = ln[:1]
        if kind == b"@":
            m = re.fullmatch(rb"@ -(\d+),(\d+) \+(\d+),(\d+)", ln)
            if not m:
                raise PatchError(f"{where}: bad hunk line")
            cur = dict(zip("abcd", map(int, m.groups())), removed=[], added=[], at=i + 1)
            hunks.append(cur)
            continue
        if cur is None or kind not in (b"-", b"+", b"<", b">"):
            raise PatchError(f"{where}: unexpected line in patch body")
        body = ln[1:]
        if kind in (b"<", b">"):
            try:
                body = bytes.fromhex(body.decode("ascii"))
            except (UnicodeDecodeError, ValueError):
                raise PatchError(f"{where}: bad hex line") from None
        if kind in (b"-", b"<"):
            if cur["added"]:
                raise PatchError(f"{where}: a '-' line after a '+' line in one hunk")
            cur["removed"].append(body)
        else:
            cur["added"].append(body)
    for h in hunks:
        if len(h["removed"]) != h["b"] or len(h["added"]) != h["d"]:
            raise PatchError(f"{name}:{h['at']}: hunk says -{h['b']} +{h['d']} lines but holds "
                             f"-{len(h['removed'])} +{len(h['added'])}")
    head["eol_except"] = eol_except
    head["hunks"] = hunks
    return head


def show(line):
    text = line.decode("utf-8", errors="replace")
    return repr(text if len(text) <= 120 else text[:117] + "...")


def apply_patch(patch, vanilla_data, name):
    """Parsed patch + vanilla file bytes -> rebuilt file bytes. Raises PatchError on any mismatch."""
    got = sha256(vanilla_data)
    if got != patch["vanilla-sha256"]:
        raise PatchError(
            f"{name}: the vanilla file {patch['vanilla']} is not the one this patch was made from.\n"
            f"    expected SHA-256 {patch['vanilla-sha256']} ({patch['vanilla-bytes']} bytes)\n"
            f"    found    SHA-256 {got} ({len(vanilla_data)} bytes)\n"
            f"    Most likely a different game version, or a different decompiler version or settings.")
    _bom, vlines, _eols = split_lines(vanilla_data)
    if len(vlines) != patch["vanilla-lines"]:
        raise PatchError(f"{name}: vanilla file has {len(vlines)} lines, header says {patch['vanilla-lines']}")
    out, pos = [], 0  # pos = number of vanilla lines used so far
    for h in patch["hunks"]:
        where = f"{name}:{h['at']}"
        start = h["a"] - 1
        if start < pos:
            raise PatchError(f"{where}: hunk starts at vanilla line {h['a']}, before the end of the one above it")
        if start + h["b"] > len(vlines):
            raise PatchError(f"{where}: hunk reaches past the end of the vanilla file ({len(vlines)} lines)")
        out.extend(vlines[pos:start])
        if len(out) + 1 != h["c"]:
            raise PatchError(f"{where}: hunk says its lines start at rebuilt line {h['c']}, "
                             f"but they would start at line {len(out) + 1}")
        for k, want in enumerate(h["removed"]):
            if vlines[start + k] != want:
                raise PatchError(
                    f"{name}:{h['at'] + 1 + k}: the '-' line is not vanilla line {start + k + 1} of {patch['vanilla']}\n"
                    f"    patch   {show(want)}\n"
                    f"    vanilla {show(vlines[start + k])}")
        out.extend(h["added"])
        pos = start + h["b"]
    out.extend(vlines[pos:])
    if len(out) != patch["result-lines"]:
        raise PatchError(f"{name}: rebuilt file has {len(out)} lines, header says {patch['result-lines']}")
    eols = [patch["result-eol"]] * len(out)
    for first, last, eol in patch["eol_except"]:
        if not 1 <= first <= last <= len(out):
            raise PatchError(f"{name}: eol-except {first}-{last} is outside the rebuilt file")
        eols[first - 1:last] = [eol] * (last - first + 1)
    if "none" in eols[:-1]:
        raise PatchError(f"{name}: only the last line can have the line ending 'none'")
    result = join_lines(patch["result-bom"] == "yes", out, eols)
    if len(result) != patch["result-bytes"] or sha256(result) != patch["result-sha256"]:
        raise PatchError(
            f"{name}: the rebuilt file is not the one the patch describes "
            f"({len(result)} bytes, SHA-256 {sha256(result)}; expected {patch['result-bytes']} bytes, "
            f"SHA-256 {patch['result-sha256']}). The patch file itself was changed or damaged.")
    return result


def find_patches(patches_dir):
    """All *.patch files under patches_dir as sorted (relative "/" path, full path) pairs."""
    found = []
    for d, _dirs, names in os.walk(patches_dir):
        for n in names:
            if n.endswith(".patch"):
                full = os.path.join(d, n)
                found.append((os.path.relpath(full, patches_dir).replace(os.sep, "/"), full))
    return sorted(found)


# Patches whose base is another mod's files (the Engine Tweaks build), kept under this folder of
# the vanilla folder. Without that folder they are skipped: the main build does not need them.
OPTIONAL_BASE = "et/"


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    if len(args) != 3 or any(f != "--force" for f in flags):
        print(__doc__.split("PATCH FILE FORMAT")[0].rstrip())
        return 2
    vanilla_dir, patches_dir, out_dir = args
    force = "--force" in flags
    for label, path in (("vanilla", vanilla_dir), ("patches", patches_dir)):
        if not os.path.isdir(path):
            print(f"ERROR: {label} folder not found: {path}")
            return 1
    patches = find_patches(patches_dir)
    if not patches:
        print(f"ERROR: no .patch files under {patches_dir}")
        return 1
    errors, results, skipped = [], [], 0
    for rel, full in patches:
        try:
            with open(full, "rb") as f:
                patch = parse_patch(f.read(), rel)
            if patch["vanilla"].startswith(OPTIONAL_BASE) and not os.path.isdir(
                    os.path.join(vanilla_dir, OPTIONAL_BASE.rstrip("/"))):
                # made against another mod's files, which this checkout does not have
                print(f"skipped  {rel}  (no {OPTIONAL_BASE} folder in {vanilla_dir})")
                skipped += 1
                continue
            if patch["target"] + ".patch" != rel:
                raise PatchError(f"{rel}: header says target {patch['target']!r}, which does not fit the file's place")
            target = os.path.join(out_dir, safe_rel(patch["target"], "target"))
            vpath = os.path.join(vanilla_dir, safe_rel(patch["vanilla"], "vanilla"))
            if not os.path.isfile(vpath):
                raise PatchError(f"{rel}: vanilla file not found: {vpath}")
            with open(vpath, "rb") as f:
                result = apply_patch(patch, f.read(), rel)
            state = "new"
            if os.path.exists(target):
                with open(target, "rb") as f:
                    same = f.read() == result
                if same:
                    state = "already there, identical"
                elif force:
                    state = "replaced (--force)"
                else:
                    raise PatchError(f"{rel}: {target} exists with other content; not overwritten "
                                     f"(move it away, or pass --force)")
            results.append((patch["target"], target, result, state))
        except PatchError as e:
            errors.append(str(e))
        except OSError as e:
            errors.append(f"{rel}: {e}")
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"\n{len(errors)} of {len(patches) - skipped} patches failed. Nothing was written.")
        return 1
    for rel, target, result, state in results:
        if not state.startswith("already"):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(result)
        print(f"ok  {rel}  ({len(result)} bytes, {state})")
    print(f"\n{len(results)} files rebuilt into {out_dir}; every vanilla hash, '-' line and result hash matched.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
