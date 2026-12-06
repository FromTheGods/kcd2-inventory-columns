"""Checks that run on every pull request and push (see .github/workflows/).

The mod itself cannot be built here: the build needs the game's own files, which are not in the
repository and must never be. So these checks guard what CAN be checked without them:

  1. files     only the kinds of file this repository is made of, only where they belong:
               an allow-list of folders, file types and file names; pictures must be pictures,
               everything else must be plain UTF-8 text; no links, no submodules, nothing large
  2. patches   every patch file is sound without the game file (hunks in order, inside the file,
               the line counts add up), aims at a file the build knows, and carries very little
               of the game's own text
  3. versions  the version numbers that must agree, agree
  4. text      our XML is well formed, our Python compiles
  5. privacy   no personal folder paths or e-mail addresses in tracked text

What no machine can check: whether the lines a patch ADDS are our own writing or pasted game
code, and whether a picture or a paragraph of text is something that should be public. A person
reads every pull request for that.

It lists files with git, so a contributor's own vanilla/ folder beside the checkout does not get
in the way. The versions and text checks read build.py and the readme from the checkout itself.

Run:  python -I tools/scripts/check_repo.py          (exit code 0 = good, 1 = problems, 2 = bad use)

      --root <dir>          check another checkout than the one this script is in
      --only a,b            run only the named checks (files, patches, versions, text, privacy)
      --unchanged <dir> <path> [<path> ...]
                            instead of the checks: every <path> (a file or folder) must hold
                            exactly the same tracked files in --root as in <dir>

How pull requests are guarded (.github/workflows/guard.yml): a pull request can edit this script
and the workflow that runs it, so its own copy cannot be the judge of the rules that must hold
whatever a pull request says. The guard workflow runs from the TARGET branch, never runs anything
from the pull request, and uses the target branch's copy of this script to check the pull
request's files ("--root pr --only files,privacy"). For a pull request from a fork it also
refuses changes to the checks themselves ("--unchanged").
"""
import importlib.util
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# ---- files: what may be tracked, and where ----
ROOT_FILES = ("README.md", "LICENSE", "CONTRIBUTING.md", "build.py", ".gitignore", ".gitattributes")
# folder -> the file types allowed in it (and below it)
FOLDERS = {
    ".github/": (".yml", ".md"),
    "dist-src/": (".txt",),
    "docs/": (".md", ".jpg", ".jpeg", ".png", ".gif"),
    "patches/": (".patch",),
    "publish/": (".txt", ".md", ".jpg", ".jpeg", ".png", ".gif"),
    "src/lua/": (".lua",),
    "src/localization/": (".xml",),
    "tests/": (".py",),
    "tools/scripts/": (".py",),
}
PICTURES = {".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
            ".png": (b"\x89PNG\r\n\x1a\n",), ".gif": (b"GIF87a", b"GIF89a")}
NAME_OK = re.compile(r"[A-Za-z0-9._/-]+")
MAX_FILE_BYTES = 1024 * 1024
REGULAR_MODES = ("100644", "100755")

# ---- patches ----
HEADER_KEYS = ("target", "vanilla", "vanilla-sha256", "vanilla-bytes", "vanilla-lines", "result-sha256",
               "result-bytes", "result-lines", "result-bom", "result-eol", "eol-except")
MAX_COMMENT_LINES = 4
MAX_PATCH_LINE_BYTES = 1000      # the longest line was 164 bytes when this was written
MAX_PATCHES_BYTES = 200 * 1024   # all patches together were 55 kB
# The patches carry our added lines and, unavoidably, the few game lines we replaced. These are
# the ceilings on those replaced game lines over all patches (3 lines, 160 bytes at the time).
MAX_GAME_LINES = 25
MAX_GAME_BYTES = 2000

# ---- privacy ----
PLACEHOLDER_NAMES = ("public", "default", "you", "name", "username", "user", "yourname", "runner", "runneradmin")
MAIL_OK_DOMAINS = ("users.noreply.github.com", "example.com", "example.org", "example.net")
MAIL_OK_ADDRESSES = ("noreply@anthropic.com", "git@github.com")
MAIL_OK_ENDINGS = (".local", ".localhost", ".test", ".invalid", ".example")


class Tracked:
    """The files git tracks in a checkout: every path, and the ones that are ordinary files."""

    def __init__(self, root):
        out = subprocess.run(["git", "-C", root, "ls-files", "-s", "-z"], capture_output=True, check=True).stdout
        self.modes = {}
        for entry in out.decode("utf-8", errors="surrogateescape").split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                self.modes[path] = meta.split(" ", 1)[0]
        self.all = sorted(self.modes)
        # only these are ever opened: a tracked link could point anywhere on the machine
        self.regular = [p for p in self.all if self.modes[p] in REGULAR_MODES and NAME_OK.fullmatch(p)]


def load(name):
    """Load a sibling script as a module (python -I does not put the script folder on the path)."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(root, rel):
    path = os.path.join(root, *rel.split("/"))
    if os.path.islink(path):
        raise OSError(f"{rel} is a link, not a file")
    with open(path, "rb") as f:
        return f.read()


def show(text):
    """A file name or a found string, safe to print (no control characters, not endless)."""
    text = "".join(ch if " " <= ch < "\x7f" else "?" for ch in str(text))
    return text if len(text) <= 120 else text[:117] + "..."


def as_text(data):
    """The bytes as text if they are plain UTF-8 text, else None."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if any(ch < " " and ch not in "\t\n\r" for ch in text):
        return None
    return text


def is_picture(rel):
    return os.path.splitext(rel)[1].lower() in PICTURES


def place_problem(rel):
    """Why this path may not be tracked, or None."""
    if "/" not in rel:
        return None if rel in ROOT_FILES else "only " + ", ".join(ROOT_FILES) + " live at the top level"
    ext = os.path.splitext(rel)[1]
    for folder, kinds in FOLDERS.items():
        if rel.startswith(folder):
            if ext not in kinds:
                return f"{folder} holds only {', '.join(kinds)} files"
            if folder == "src/localization/" and not os.path.basename(rel).startswith("text__"):
                return "the mod's text files are named text__<modid>.xml"
            return None
    return ("not a folder this repository uses (" + ", ".join(FOLDERS) + "). Game files, decompiled "
            "scripts and build output are never tracked; edits to game scripts go in patches/")


def check_files(root, tracked):
    problems = []
    for rel in tracked.all:
        name = show(rel)
        if not NAME_OK.fullmatch(rel):
            problems.append(f"{name}: file names may use only letters, digits and . _ - /")
            continue
        if tracked.modes[rel] not in REGULAR_MODES:
            problems.append(f"{name}: links and submodules are not accepted (git mode {tracked.modes[rel]})")
            continue
        why = place_problem(rel)
        if why:
            problems.append(f"{name}: {why}")
            continue
        try:
            data = read(root, rel)
        except OSError as e:
            problems.append(f"{name}: cannot be read ({show(e)})")
            continue
        if len(data) > MAX_FILE_BYTES:
            problems.append(f"{name}: {len(data)} bytes, over the {MAX_FILE_BYTES} byte limit")
        if is_picture(rel):
            if not data.startswith(PICTURES[os.path.splitext(rel)[1].lower()]):
                problems.append(f"{name}: is not the kind of picture its name says")
        elif as_text(data) is None:
            problems.append(f"{name}: is not plain UTF-8 text (binary data, or text in another encoding)")
    return problems


def patch_structure(patch, rel):
    """Problems in a parsed patch that show without the game file."""
    problems = []
    for key in ("vanilla-sha256", "result-sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", patch[key]):
            problems.append(f"{rel}: {key} is not a SHA-256")
    end, shift = 0, 0   # last vanilla line used so far; lines added minus lines removed so far
    for h in patch["hunks"]:
        where = f"{rel}:{h['at']}"
        first = h["a"]
        if first < 1 or (h["b"] > 0 and first <= end) or (h["b"] == 0 and first < end + 1):
            problems.append(f"{where}: hunk is out of order or overlaps the one before")
        if first + h["b"] - 1 > patch["vanilla-lines"] or first > patch["vanilla-lines"] + 1:
            problems.append(f"{where}: hunk reaches past the end of the game file ({patch['vanilla-lines']} lines)")
        if h["c"] != first + shift:
            problems.append(f"{where}: hunk says its lines land at {h['c']}, the hunks before put them at {first + shift}")
        if h["b"] == 0 and h["d"] == 0:
            problems.append(f"{where}: empty hunk")
        end = max(end, first + h["b"] - 1)
        shift += h["d"] - h["b"]
    if patch["result-lines"] != patch["vanilla-lines"] + shift:
        problems.append(f"{rel}: result-lines is {patch['result-lines']} but the hunks give "
                        f"{patch['vanilla-lines'] + shift}")
    for first, last, _eol in patch["eol_except"]:
        if not 1 <= first <= last <= patch["result-lines"]:
            problems.append(f"{rel}: eol-except {first}-{last} is outside the rebuilt file")
    return problems


def patch_surface(data, rel):
    """Problems in the raw patch text: places where text could ride along unseen."""
    problems = []
    lines = [ln[:-1] if ln.endswith(b"\r") else ln for ln in data.split(b"\n")]
    comments, in_body = 0, False
    for n, ln in enumerate(lines, 1):
        if len(ln) > MAX_PATCH_LINE_BYTES:
            problems.append(f"{rel}:{n}: line of {len(ln)} bytes (limit {MAX_PATCH_LINE_BYTES})")
        if in_body:
            if ln[:1] in (b"<", b">"):
                problems.append(f"{rel}:{n}: hex lines are not accepted here; ask a maintainer if a line "
                                "really is not plain text")
        elif ln == b"---":
            in_body = True
        elif ln.startswith(b"#"):
            comments += 1
        elif n > 1 and ln.strip():
            key = ln.split(b": ", 1)[0].decode("utf-8", errors="replace")
            if key not in HEADER_KEYS:
                problems.append(f"{rel}:{n}: unknown header field {show(key)!r}")
    if comments > MAX_COMMENT_LINES:
        problems.append(f"{rel}: {comments} comment lines in the header (limit {MAX_COMMENT_LINES})")
    return problems


def check_patches(root, tracked):
    problems = []
    ap, mp = load("apply_patches"), load("make_patches")
    seen, game_lines, game_bytes, total = set(), 0, 0, 0
    for rel in tracked.regular:
        if not rel.startswith("patches/") or not rel.endswith(".patch"):
            continue   # anything else under patches/ is the files check's business
        data = read(root, rel)
        total += len(data)
        try:
            patch = ap.parse_patch(data, rel)
        except (ap.PatchError, ValueError) as e:
            problems.append(show(e) if isinstance(e, ap.PatchError) else f"{rel}: cannot be read as a patch ({show(e)})")
            continue
        problems += patch_surface(data, rel) + patch_structure(patch, rel)
        target = patch["target"]
        if rel != "patches/" + target + ".patch":
            problems.append(f"{rel}: its target is {show(target)!r}, so it should be named patches/{show(target)}.patch")
        if target not in mp.MAPPING:
            problems.append(f"{rel}: target {show(target)!r} is not in MAPPING in make_patches.py")
        elif patch["vanilla"] != mp.MAPPING[target]:
            problems.append(f"{rel}: made against {show(patch['vanilla'])!r}, MAPPING says {mp.MAPPING[target]!r}")
        seen.add(target)
        removed = [ln for h in patch["hunks"] for ln in h["removed"]]
        game_lines += len(removed)
        game_bytes += sum(len(ln) for ln in removed)
    for target in sorted(set(mp.MAPPING) - seen):
        problems.append(f"patches/{target}.patch is missing or unreadable (MAPPING in make_patches.py lists it)")
    if game_lines > MAX_GAME_LINES or game_bytes > MAX_GAME_BYTES:
        problems.append(f"the patches carry {game_lines} lines ({game_bytes} bytes) of the game's own text; the "
                        f"limit is {MAX_GAME_LINES} lines and {MAX_GAME_BYTES} bytes. Patches must hold our "
                        "additions, not copies of game code.")
    if total > MAX_PATCHES_BYTES:
        problems.append(f"the patches are {total} bytes together, over the limit of {MAX_PATCHES_BYTES}")
    return problems


def read_text(root, tracked, rel, problems):
    if rel not in tracked.regular:
        problems.append(f"{rel} is missing")
        return None
    text = as_text(read(root, rel))
    if text is None:
        problems.append(f"{rel} is not plain UTF-8 text")
    return text


def find(pattern, text, what, problems):
    m = re.search(pattern, text, re.M)
    if not m:
        problems.append(f"could not find {what}")
        return None
    return m.group(1)


def check_versions(root, tracked):
    problems = []
    build = read_text(root, tracked, "build.py", problems)
    readme = read_text(root, tracked, "dist-src/README.txt", problems)
    if build is None or readme is None:
        return problems
    version = find(r'^VERSION = "([^"]+)"', build, "VERSION in build.py", problems)
    game = find(r'^GAME_VERSION = "([^"]+)"', build, "GAME_VERSION in build.py", problems)
    first_line = readme.splitlines()[0] if readme.strip() else ""
    readme_version = find(r"\(version ([^)]+)\)", first_line, "the version on line 1 of dist-src/README.txt", problems)
    if version and readme_version and version != readme_version:
        problems.append(f"build.py says version {version}, dist-src/README.txt says {show(readme_version)}")
    if game and not re.search(r"game version " + re.escape(game) + r"(?![\d.]*\d)", readme):
        problems.append(f"dist-src/README.txt does not name game version {show(game)} (GAME_VERSION in build.py)")
    mp = load("make_patches")
    if game and mp.GAME_VERSION != game:
        problems.append(f"GAME_VERSION is {show(game)} in build.py and {mp.GAME_VERSION} in make_patches.py")
    if version and not re.fullmatch(r"\d+\.\d+(\.\d+)?", version):
        problems.append(f"VERSION {show(version)!r} in build.py is not a plain number like 0.10.0")
    return problems


def check_text(root, tracked):
    problems = []
    for rel in tracked.regular:
        if rel.endswith(".xml"):
            text = as_text(read(root, rel))
            if text is None:
                problems.append(f"{rel}: XML must be plain UTF-8 text")
                continue
            # Pull requests are untrusted input. Our XML needs no DTD, and a DTD is how an XML
            # file makes a parser fetch other files or blow up in size, so refuse it unparsed.
            if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
                problems.append(f"{rel}: XML with a DOCTYPE or ENTITY declaration is not accepted")
                continue
            try:
                ET.fromstring(text.encode("utf-8"))
            except ET.ParseError as e:
                problems.append(f"{rel}: not well-formed XML ({show(e)})")
        if rel.endswith(".py"):
            try:
                compile(read(root, rel), rel, "exec")   # compiles only; nothing in the file is run
            except SyntaxError as e:
                problems.append(f"{rel}:{e.lineno}: does not compile ({show(e.msg)})")
            except (ValueError, MemoryError, RecursionError, OverflowError) as e:
                problems.append(f"{rel}: cannot be compiled ({type(e).__name__})")
    build = as_text(read(root, "build.py")) if "build.py" in tracked.regular else None
    mod_id = re.search(r'^MOD_ID = "([a-z_]+)"', build or "", re.M)
    if not mod_id:
        problems.append("could not find MOD_ID in build.py")
    else:
        for need, why in ((f"src/localization/text__{mod_id.group(1)}.xml", "the game finds a mod's text file by that name"),
                          (f"src/lua/{mod_id.group(1)}.lua", "the build ships it as the mod's init script")):
            if need not in tracked.regular:
                problems.append(f"{need} is missing ({why})")
    return problems


USER_FOLDER = re.compile(
    r"(?:(?i:[A-Za-z]:|\$)[\\/]+(?i:Users)[\\/]+"   # C:\Users\name  c:/users/name  \\host\c$\Users\name
    r"|/Users/|/home/)"                             # /Users/name  /c/Users/name  /home/name
    r"([^\\/\s<>\"'`%$*|?:,;)\]]+)")
MAIL = re.compile(r"([A-Za-z0-9._%+-]+)@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})")
MAIL_SPELT = re.compile(r"[A-Za-z0-9._%+-]+\s*[\[(]\s*at\s*[\])]\s*[A-Za-z0-9-]+\s*(?:\.|[\[(]\s*dot\s*[\])])\s*[A-Za-z]{2,}", re.I)


def mail_ok(local, domain):
    domain, address = domain.lower(), (local + "@" + domain).lower()
    return (address in MAIL_OK_ADDRESSES or domain in MAIL_OK_DOMAINS
            or any(domain.endswith("." + d) for d in ("example.com", "example.org", "example.net"))
            or domain.endswith(MAIL_OK_ENDINGS))


def check_privacy(root, tracked):
    problems = []
    for rel in tracked.regular:
        if is_picture(rel):
            continue
        text = as_text(read(root, rel))
        if text is None:
            continue   # the files check reports a file that is not text
        for n, line in enumerate(text.splitlines(), 1):
            for m in USER_FOLDER.finditer(line):
                if m.group(1).lower() not in PLACEHOLDER_NAMES:
                    problems.append(f"{rel}:{n}: a personal folder path ({show(m.group(0))})")
            for m in MAIL.finditer(line):
                if not mail_ok(m.group(1), m.group(2)):
                    problems.append(f"{rel}:{n}: an e-mail address ({show(m.group(0))})")
            for m in MAIL_SPELT.finditer(line):
                problems.append(f"{rel}:{n}: an e-mail address ({show(m.group(0))})")
    return problems


CHECKS = (("files", check_files), ("patches", check_patches), ("versions", check_versions),
          ("text", check_text), ("privacy", check_privacy))


def run(root, only=None):
    """All problems found, as (check name, message) pairs, and the number of tracked files."""
    tracked = Tracked(root)
    problems = []
    for name, fn in CHECKS:
        if only is not None and name not in only:
            continue
        try:
            problems += [(name, p) for p in fn(root, tracked)]
        except Exception as e:   # a check that falls over must fail the run, with a line a person can read
            problems.append((name, f"the check could not finish: {type(e).__name__}: {show(e)}"))
    return problems, len(tracked.all)


def unchanged(root, trusted, paths):
    """Problems if any of the paths holds different tracked files in root than in trusted."""
    problems = []
    theirs, ours = Tracked(root), Tracked(trusted)

    def under(tracked, path):
        return {p for p in tracked.all if p == path or p.startswith(path.rstrip("/") + "/")}

    for path in paths:
        a, b = under(theirs, path), under(ours, path)
        for rel in sorted(a | b):
            if rel not in b:
                problems.append(f"{show(rel)}: added")
            elif rel not in a:
                problems.append(f"{show(rel)}: removed")
            elif theirs.modes[rel] != ours.modes[rel] or rel not in theirs.regular or read(root, rel) != read(trusted, rel):
                problems.append(f"{show(rel)}: changed")
    return problems


def main(argv):
    root, only, trusted, paths = ROOT, None, None, []
    args = list(argv)
    names = [name for name, _fn in CHECKS]
    while args:
        arg = args.pop(0)
        if arg == "--root" and args:
            root = os.path.abspath(args.pop(0))
        elif arg == "--only" and args:
            only = [n for n in args.pop(0).split(",") if n]
        elif arg == "--unchanged" and len(args) >= 2:
            trusted, paths, args = os.path.abspath(args[0]), args[1:], []
        else:
            print(f"unknown or incomplete option: {show(arg)}")
            print(__doc__)
            return 2
    if only is not None and (not only or any(n not in names for n in only)):
        print(f"--only takes one or more of: {', '.join(names)}")
        return 2
    if trusted is not None:
        if only is not None:
            print("--unchanged and --only do not go together")
            return 2
        problems = unchanged(root, trusted, paths)
        for p in problems:
            print(f"[unchanged] {p}")
        if problems:
            print()
            print("A pull request from a fork may not change the checks themselves. "
                  "Ask a maintainer to make this change.")
            return 1
        print(f"Unchanged: {', '.join(paths)}")
        return 0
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
