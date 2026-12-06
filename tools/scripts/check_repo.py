"""Checks that run on every pull request and push (see .github/workflows/check.yml).

The mod itself cannot be built here: the build needs the game's own files, which are not in the
repository and must never be. So these checks guard what CAN be checked without them:

  1. files     no game files or build output are tracked; nothing large; no archive or binary
               types that have no business here
  2. patches   every patch file is well formed, targets a file the build knows, and the amount
               of game text carried in the patches stays tiny
  3. versions  the version numbers that must agree, agree
  4. text      our XML is well formed, our Python compiles
  5. privacy   no personal folder paths or e-mail addresses in tracked text

It looks only at files git tracks, so a contributor's own vanilla/ folder beside the checkout
does not get in the way.

Run:  python -I tools/scripts/check_repo.py          (exit code 0 = all good, 1 = problems found)

      --root <dir>     check another checkout than the one this script is in
      --only a,b       run only the named checks (files, patches, versions, text, privacy)

On a pull request the workflow also runs the TARGET branch's copy of this script over the pull
request's files, with "--only files,privacy". A pull request can change this script, so its own
copy cannot be the only judge of the two rules that must not be talked around: no game files,
no personal data. Those two checks need nothing but the list of files, so the older copy can
always run them.
"""
import importlib.util
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# Folders that hold the game's files, things made from them, or build output. Never tracked.
FORBIDDEN_DIRS = ("vanilla/", "build/", "dist/", "tools/ffdec/", "tools/ffdec-download/", "src/generated/")
# Under src/ only the two folders that are entirely ours are tracked; the rest is rebuilt from patches/.
SRC_ALLOWED = ("src/lua/", "src/localization/")
# Game file types, archives and programs. A change that needs one of these needs a talk first.
FORBIDDEN_EXT = (".gfx", ".swf", ".pak", ".dds", ".tbl", ".exe", ".dll", ".jar", ".zip", ".7z",
                 ".rar", ".bin", ".pyc")
MAX_FILE_BYTES = 1024 * 1024
# The patches carry our added lines and, unavoidably, the few game lines we replaced. This is the
# ceiling on those replaced game lines over all patches (3 when this check was written).
MAX_GAME_LINES = 25
TEXT_EXT = (".py", ".md", ".txt", ".xml", ".lua", ".patch", ".yml", ".yaml", ".as", ".json", ".cfg")
EMAIL_OK = ("noreply@anthropic.com", "users.noreply.github.com", "@example.com", "@example.org")


def load(name):
    """Load a sibling script as a module (python -I does not put the script folder on the path)."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tracked(root):
    out = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, check=True).stdout
    return sorted(p for p in out.decode("utf-8").split("\0") if p)


def read(root, rel):
    with open(os.path.join(root, *rel.split("/")), "rb") as f:
        return f.read()


def check_files(root, files):
    problems = []
    for rel in files:
        low = rel.lower()
        if any(low.startswith(d) for d in FORBIDDEN_DIRS):
            problems.append(f"{rel}: this folder holds game files or build output and must not be tracked")
        elif low.startswith("src/") and not any(low.startswith(d) for d in SRC_ALLOWED):
            problems.append(f"{rel}: only src/lua and src/localization are tracked; "
                            "edits to game scripts go in patches/ (tools/scripts/make_patches.py)")
        if low.endswith(FORBIDDEN_EXT):
            problems.append(f"{rel}: files of this type are not accepted")
        path = os.path.join(root, *rel.split("/"))
        if os.path.isfile(path) and os.path.getsize(path) > MAX_FILE_BYTES:
            problems.append(f"{rel}: {os.path.getsize(path)} bytes, over the {MAX_FILE_BYTES} byte limit")
    return problems


def check_patches(root, files):
    problems = []
    ap, mp = load("apply_patches"), load("make_patches")
    patches = [f for f in files if f.startswith("patches/")]
    seen, game_lines = set(), 0
    for rel in patches:
        if not rel.endswith(".patch"):
            problems.append(f"{rel}: only .patch files belong in patches/")
            continue
        try:
            patch = ap.parse_patch(read(root, rel), rel)
        except ap.PatchError as e:
            problems.append(str(e))
            continue
        target = patch["target"]
        if rel != "patches/" + target + ".patch":
            problems.append(f"{rel}: its target is {target!r}, so it should be named patches/{target}.patch")
        if target not in mp.MAPPING:
            problems.append(f"{rel}: target {target!r} is not in MAPPING in make_patches.py")
        elif patch["vanilla"] != mp.MAPPING[target]:
            problems.append(f"{rel}: made against {patch['vanilla']!r}, MAPPING says {mp.MAPPING[target]!r}")
        seen.add(target)
        game_lines += sum(len(h["removed"]) for h in patch["hunks"])
    for target in sorted(set(mp.MAPPING) - seen):
        problems.append(f"patches/{target}.patch is missing (MAPPING in make_patches.py lists it)")
    if game_lines > MAX_GAME_LINES:
        problems.append(f"the patches carry {game_lines} lines of the game's own text, over the limit of "
                        f"{MAX_GAME_LINES}. Patches must hold our additions, not copies of game code.")
    return problems


def find(pattern, text, what, problems):
    m = re.search(pattern, text, re.M)
    if not m:
        problems.append(f"could not find {what}")
        return None
    return m.group(1)


def check_versions(root, files):
    problems = []
    build = read(root, "build.py").decode("utf-8")
    version = find(r'^VERSION = "([^"]+)"', build, "VERSION in build.py", problems)
    game = find(r'^GAME_VERSION = "([^"]+)"', build, "GAME_VERSION in build.py", problems)
    readme = read(root, "dist-src/README.txt").decode("utf-8")
    readme_version = find(r"\(version ([^)]+)\)", readme.splitlines()[0], "the version on line 1 of dist-src/README.txt", problems)
    if version and readme_version and version != readme_version:
        problems.append(f"build.py says version {version}, dist-src/README.txt says {readme_version}")
    if game and f"game version {game}" not in readme:
        problems.append(f"dist-src/README.txt does not name game version {game} (GAME_VERSION in build.py)")
    mp = load("make_patches")
    if game and mp.GAME_VERSION != game:
        problems.append(f"GAME_VERSION is {game} in build.py and {mp.GAME_VERSION} in make_patches.py")
    if version and not re.fullmatch(r"\d+\.\d+(\.\d+)?", version):
        problems.append(f"VERSION {version!r} in build.py is not a plain number like 0.10.0")
    return problems


def check_text(root, files):
    problems = []
    for rel in files:
        if rel.endswith(".xml"):
            data = read(root, rel)
            # Pull requests are untrusted input. Our XML needs no DTD, and a DTD is how an XML
            # file makes a parser fetch other files or blow up in size, so refuse it unparsed.
            if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
                problems.append(f"{rel}: XML with a DOCTYPE or ENTITY declaration is not accepted")
                continue
            try:
                ET.fromstring(data)
            except ET.ParseError as e:
                problems.append(f"{rel}: not well-formed XML ({e})")
        if rel.endswith(".py"):
            try:
                compile(read(root, rel), rel, "exec")
            except SyntaxError as e:
                problems.append(f"{rel}:{e.lineno}: does not compile ({e.msg})")
    build = read(root, "build.py").decode("utf-8")
    mod_id = re.search(r'^MOD_ID = "([^"]+)"', build, re.M)
    if mod_id:
        need = f"src/localization/text__{mod_id.group(1)}.xml"
        if need not in files:
            problems.append(f"{need} is missing (the game finds a mod's text file by that name)")
        need = f"src/lua/{mod_id.group(1)}.lua"
        if need not in files:
            problems.append(f"{need} is missing (the build ships it as the mod's init script)")
    return problems


def check_privacy(root, files):
    problems = []
    for rel in files:
        if not rel.lower().endswith(TEXT_EXT):
            continue
        text = read(root, rel).decode("utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            # a real user folder, not a placeholder such as C:\Users\<you> or %USERPROFILE%
            m = re.search(r"[A-Za-z]:[\\/]+Users[\\/]+([A-Za-z0-9._-]+)", line)
            if m and m.group(1).lower() not in ("public", "default", "you", "name", "username", "user"):
                problems.append(f"{rel}:{n}: a personal folder path ({m.group(0)})")
            for mail in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", line):
                if not any(ok in mail for ok in EMAIL_OK):
                    problems.append(f"{rel}:{n}: an e-mail address ({mail})")
    return problems


CHECKS = (("files", check_files), ("patches", check_patches), ("versions", check_versions),
          ("text", check_text), ("privacy", check_privacy))


def run(root, only=None):
    """All problems found, as (check name, message) pairs, and the number of tracked files."""
    files = tracked(root)
    checks = [(name, fn) for name, fn in CHECKS if only is None or name in only]
    return [(name, p) for name, fn in checks for p in fn(root, files)], len(files)


def main(argv):
    root, only = ROOT, None
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--root" and args:
            root = os.path.abspath(args.pop(0))
        elif arg == "--only" and args:
            only = [n for n in args.pop(0).split(",") if n]
        else:
            print(f"unknown or incomplete option: {arg}")
            print(__doc__)
            return 2
    names = [name for name, _fn in CHECKS]
    if only is not None and (not only or any(n not in names for n in only)):
        print(f"--only takes one or more of: {', '.join(names)}")
        return 2
    problems, count = run(root, only)
    for name, p in problems:
        print(f"[{name}] {p}")
    ran = len(names if only is None else only)
    if problems:
        print()
        print(f"{len(problems)} problem(s) in {count} tracked files.")
        return 1
    print(f"All checks passed ({count} tracked files, {ran} of {len(names)} checks).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
