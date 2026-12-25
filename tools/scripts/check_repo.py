"""Checks that run on every pull request and push (see .github/workflows/).

The mod itself cannot be built here: the build needs the game's own files, which are not in the
repository and must never be. So these checks guard what CAN be checked without them:

  1. files     only the kinds of file this repository is made of, only where they belong:
               an allow-list of folders, file types and file names; pictures must be pictures,
               everything else must be plain UTF-8 text; no links, no submodules, nothing large;
               our own ActionScript (src/ours/) holds nothing at its top level but functions and
               variables with our names (Xs..., fc_xs..., g_Xs...)
  2. patches   every patch file is sound without the game file (hunks in order, inside the file,
               the line counts add up), aims at a file the build knows, and carries very little
               of the game's own text; the marker lines the patches add name exactly the files
               tracked under src/ours/, each once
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
      --unchanged-since <commit> <path> [<path> ...]
                            instead of the checks: every <path> (a file or folder) must hold
                            exactly the same tracked files now as in <commit>

How pull requests are judged: a pull request can edit this script and the workflow that runs it,
so its own copy cannot be the only judge of the rules that must hold whatever a pull request
says. Before merging, a maintainer runs tools/scripts/review_pr.py from a checkout of main. It
uses main's copy of this script, and of the patch tools, to check the pull request's files (the
files, privacy and patches rules, through run() below), and unchanged_since() to see whether the
pull request changes the checks themselves. Nothing from the pull request is run.
"""
import importlib.util
import os
import posixpath
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# ---- files: what may be tracked, and where ----
# No .gitattributes, here or in any folder: it can make the files a checkout hands out differ
# from what git stores (filters, encodings), and these checks read the checkout.
ROOT_FILES = ("README.md", "LICENSE", "CONTRIBUTING.md", "build.py", ".gitignore")
MOD_ID = "inventory_columns"
# folder -> the file types allowed in it (and below it)
FOLDERS = {
    ".github/": (".yml", ".md"),
    "dist-src/": (".txt",),
    "docs/": (".md", ".jpg", ".jpeg", ".png", ".gif"),
    "patches/": (".patch",),
    "publish/": (".txt", ".md", ".jpg", ".jpeg", ".png", ".gif"),
    "src/lua/": (".lua",),
    "src/localization/": (".xml",),
    # our own ActionScript, spliced into the game's scripts by build.py (tools/scripts/splice.py)
    "src/ours/": (".as",),
    # .mjs: the Node tests of the auto equip code; .txt: their inventories, as "dump" log lines
    "tests/": (".py", ".mjs", ".txt"),
    "tools/scripts/": (".py",),
}
PICTURES = {".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
            ".png": (b"\x89PNG\r\n\x1a\n",), ".gif": (b"GIF87a", b"GIF89a")}
NAME_OK = re.compile(r"[A-Za-z0-9._/-]+")
MAX_FILE_BYTES = 1024 * 1024
MAX_TEXT_LINE = 2000   # the longest line was 312 characters; a far longer one is data, not writing
# what a picture file must end with, and what must not be inside one
PICTURE_ENDS = {".jpg": (b"\xff\xd9",), ".jpeg": (b"\xff\xd9",), ".png": (b"IEND\xaeB`\x82",), ".gif": (b";",)}
PICTURE_BANNED = ((b"PK\x03\x04", "an archive"), (b"Exif\x00", "camera or location data (Exif)"),
                  (b"ns.adobe.com/xap", "editing-program data (XMP)"))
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
PLACEHOLDER_NAMES = ("public", "default", "shared", "you", "me", "name", "username", "user", "yourname",
                     "your-name", "your_name", "admin", "administrator", "runner", "runneradmin", "deck")
MAIL_OK_DOMAINS = ("users.noreply.github.com", "example.com", "example.org", "example.net")
MAIL_OK_ADDRESSES = ("noreply@anthropic.com", "git@github.com")
MAIL_OK_ENDINGS = (".local", ".localhost", ".test", ".invalid", ".example")


class NotACheckout(Exception):
    pass


REV_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9^~_.-]*")


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True)


class Tracked:
    """The files git tracks in a checkout: every path, and the ones that are ordinary files."""

    def __init__(self, root):
        # The folder must be the top of its own checkout. Asked about a plain folder inside
        # another checkout, git would answer for the outer one and list nothing here.
        top = git(root, "rev-parse", "--show-toplevel")
        top_dir = top.stdout.decode("utf-8", errors="replace").strip()
        if top.returncode != 0 or not top_dir or not os.path.isdir(top_dir) or not os.path.samefile(top_dir, root):
            raise NotACheckout(f"{root} is not the top folder of a git checkout")
        out = git(root, "ls-files", "-s", "-z")
        if out.returncode != 0:
            raise NotACheckout(f"git could not list the files in {root}")
        self.modes, self.blobs = {}, {}
        for entry in out.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                self.modes[path], self.blobs[path] = meta.split(" ")[:2]
        self.root = root
        self.all = sorted(self.modes)
        # only these are ever opened: a tracked link could point anywhere on the machine
        self.regular = [p for p in self.all if self.modes[p] in REGULAR_MODES and NAME_OK.fullmatch(p)]

    def read(self, rel):
        return read(self.root, rel)


def tree_entries(repo, rev):
    """{path: (mode, content id)} of every file in a commit, as git stores it."""
    if not REV_OK.fullmatch(rev):
        raise NotACheckout(f"not a commit name this script accepts: {show(rev)}")
    out = git(repo, "ls-tree", "-r", "-z", rev)
    if out.returncode != 0:
        raise NotACheckout(f"git does not know the commit {show(rev)} in {repo}")
    entries = {}
    for entry in out.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            mode, _kind, blob = meta.split(" ")
            entries[path] = (mode, blob)
    return entries


class TrackedAt:
    """The files of one commit, read straight from git's store.

    Nothing is written to disk. That matters for a stranger's commit: writing its files out (a
    checkout) lets git run filters such as git-lfs on them, lets two names that differ only in
    capitals overwrite each other on Windows, and turns tracked links into real links.
    """

    def __init__(self, repo, rev):
        self.repo = repo
        entries = tree_entries(repo, rev)
        self.modes = {p: mode for p, (mode, _blob) in entries.items()}
        self.blobs = {p: blob for p, (_mode, blob) in entries.items()}
        self.all = sorted(self.modes)
        self.regular = [p for p in self.all if self.modes[p] in REGULAR_MODES and NAME_OK.fullmatch(p)]
        self._cache = {}

    def read(self, rel):
        if rel not in self.regular:
            raise OSError(f"{rel} is not an ordinary file in this commit")
        if rel not in self._cache:
            out = git(self.repo, "cat-file", "blob", self.blobs[rel])
            if out.returncode != 0:
                raise OSError(f"git could not read {rel}")
            self._cache[rel] = out.stdout
        return self._cache[rel]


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
            if folder == "src/localization/" and rel != f"src/localization/text__{MOD_ID}.xml":
                return f"the only file here is text__{MOD_ID}.xml (the game's own text files are named text__ too)"
            return None
    return ("not a folder this repository uses (" + ", ".join(FOLDERS) + "). Game files, decompiled "
            "scripts and build output are never tracked; edits to game scripts go in patches/")


def check_files(root, tracked):
    problems = []
    folded = {}
    for rel in tracked.all:
        folded.setdefault(rel.casefold(), []).append(rel)
    for names in folded.values():
        if len(names) > 1:
            problems.append(f"{' and '.join(show(n) for n in names)}: names that differ only in capitals; "
                            "on Windows and macOS only one of them would exist")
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
            data = tracked.read(rel)
        except OSError as e:
            problems.append(f"{name}: cannot be read ({show(e)})")
            continue
        if len(data) > MAX_FILE_BYTES:
            problems.append(f"{name}: {len(data)} bytes, over the {MAX_FILE_BYTES} byte limit")
        if is_picture(rel):
            ext = os.path.splitext(rel)[1].lower()
            if not data.startswith(PICTURES[ext]) or not data.endswith(PICTURE_ENDS[ext]):
                problems.append(f"{name}: is not the kind of picture its name says, or has data after its end")
            for marker, what in PICTURE_BANNED:
                if marker in data:
                    problems.append(f"{name}: holds {what}; save the picture again without it")
        else:
            text = as_text(data)
            if text is None:
                problems.append(f"{name}: is not plain UTF-8 text (binary data, or text in another encoding)")
            elif any(len(line) > MAX_TEXT_LINE for line in text.splitlines()):
                problems.append(f"{name}: has a line over {MAX_TEXT_LINE} characters; that is data, not writing")
            elif rel.startswith(OURS):
                problems += ours_problems(rel, text)
    return problems


OURS = "src/ours/"
MAX_FOREIGN_SHOWN = 5


def ours_problems(rel, text):
    """Why a file under src/ours/ does not look like ours alone.

    Everything of ours has a name of ours: functions Xs... and fc_xs..., variables g_Xs..., class
    members Xs..., XS_... and X<Name>. A game function, or a loose statement, at the top level of
    such a file is refused. This cannot tell whose words the lines inside a function are.
    """
    sp = load("splice")
    problems = []
    if "/*XS_OURS:" in text:
        problems.append(f"{rel}: holds a marker line itself; a spliced file cannot splice another")
    if "/*XS_DATA*/" in text and not sp.is_members(rel):
        problems.append(f"{rel}: the XS_DATA line belongs in a class members file (*{sp.MEMBERS_END})")
    foreign = sp.foreign_lines(rel, text)
    for n, line in foreign[:MAX_FOREIGN_SHOWN]:
        problems.append(f"{rel}:{n}: not one of ours by name ({show(line.strip())}). src/ours/ holds only "
                        "our own functions and variables; lines inside a game function stay in patches/")
    if len(foreign) > MAX_FOREIGN_SHOWN:
        problems.append(f"{rel}: and {len(foreign) - MAX_FOREIGN_SHOWN} more such lines")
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
    ap, mp, sp = load("apply_patches"), load("make_patches"), load("splice")
    seen, game_lines, game_bytes, total = set(), 0, 0, 0
    asked = {}   # src/ours file -> the patch lines that ask for it
    for rel in tracked.regular:
        if not rel.startswith("patches/") or not rel.endswith(".patch"):
            continue   # anything else under patches/ is the files check's business
        data = tracked.read(rel)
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
        for h in patch["hunks"]:
            for k, ln in enumerate(h["added"]):
                line = ln.decode("utf-8", errors="replace")
                where = f"{rel}:{h['at'] + 1 + h['b'] + k}"
                name = sp.marker_path(line)
                if name is not None:
                    # once per build: the other mod's build asks for the same files again
                    asked.setdefault((target.startswith(mp.OPTIONAL_BASE), name), []).append(where)
                elif "XS_OURS" in line:
                    problems.append(f"{where}: looks like a marker line for src/ours/ but is not one "
                                    "(/*XS_OURS:<folder>/<file>.as*/ alone on its line)")
    ours = {p[len(OURS):] for p in tracked.regular if p.startswith(OURS)}
    for (_other, name), places in sorted(asked.items()):
        if name not in ours:
            problems.append(f"{places[0]}: the marker names {OURS}{show(name)}, which is not a tracked file "
                            "(new file not added to git yet?)")
        if len(places) > 1:
            problems.append(f"{OURS}{show(name)} is asked for {len(places)} times ({', '.join(places)}); "
                            "the build puts a file in once")
    for name in sorted(ours - {name for other, name in asked if not other}):
        problems.append(f"{OURS}{show(name)}: no patch adds a marker line for it, so it is never built in")
    for target in sorted(set(mp.MAPPING) - seen - set(mp.NOT_YET)):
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
    text = as_text(tracked.read(rel))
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
            text = as_text(tracked.read(rel))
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
                compile(tracked.read(rel), rel, "exec")   # compiles only; nothing in the file is run
            except SyntaxError as e:
                problems.append(f"{rel}:{e.lineno}: does not compile ({show(e.msg)})")
            except (ValueError, MemoryError, RecursionError, OverflowError) as e:
                problems.append(f"{rel}: cannot be compiled ({type(e).__name__})")
    build = as_text(tracked.read("build.py")) if "build.py" in tracked.regular else None
    mod_id = re.search(r'^MOD_ID = "([a-z_]+)"', build or "", re.M)
    if not mod_id:
        problems.append("could not find MOD_ID in build.py")
    elif mod_id.group(1) != MOD_ID:
        problems.append(f"MOD_ID is {mod_id.group(1)!r} in build.py and {MOD_ID!r} in check_repo.py")
    else:
        for need, why in ((f"src/localization/text__{MOD_ID}.xml", "the game finds a mod's text file by that name"),
                          (f"src/lua/{MOD_ID}.lua", "the build ships it as the mod's init script")):
            if need not in tracked.regular:
                problems.append(f"{need} is missing ({why})")
    problems += picture_links(tracked)
    return problems


PICTURE_LINK = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def picture_links(tracked):
    """A picture shown in our Markdown must be a file in the repo, or the page shows a broken image."""
    problems = []
    for rel in tracked.regular:
        if not rel.endswith(".md"):
            continue
        text = as_text(tracked.read(rel))
        if text is None:
            continue
        folder = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
        for target in PICTURE_LINK.findall(text):
            if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith(("#", "//")):
                continue   # a web address or an anchor, not a file of ours
            file = target.split("#", 1)[0]
            path = posixpath.normpath(file.lstrip("/") if file.startswith("/") else folder + file)
            if path not in tracked.regular:
                problems.append(f"{rel}: shows picture {show(target)}, which is not in the repo")
    return problems


FOLDER_NAME = r"([^\\/\s<>\[\]\"'`%$*|?:,;)]+)"
# \Users\name with a drive, a share or nothing before it; C:/Users/name; the Windows XP form
WINDOWS_FOLDER = re.compile(r"(?i:\\+Users\\+|[A-Za-z]:/+Users/+|Documents and Settings[\\/]+)" + FOLDER_NAME)
# /Users/name  /c/users/name  /mnt/c/Users/name  /home/name   (a web address is told apart in code)
UNIX_FOLDER = re.compile(r"(?:(?i:/users/)|/home/)" + FOLDER_NAME)
TILDE_FOLDER = re.compile(r"(?<![\w/~])~([A-Za-z][\w.-]*)/")
WEB_BEFORE = re.compile(r"://|[A-Za-z0-9-]+\.[A-Za-z]{2,}(?::\d+)?$")
MAIL = re.compile(r"([A-Za-z0-9._%+-]{1,64})(?:@|%40)((?:[A-Za-z0-9-]+\.)+([A-Za-z]{2,}))")
MAIL_SPELT = re.compile(r"[A-Za-z0-9._%+-]{1,64}\s*[\[(]\s*at\s*[\])]\s*[A-Za-z0-9-]+\s*(?:\.|[\[(]\s*dot\s*[\])])\s*[A-Za-z]{2,}", re.I)
# "icon@2x.png" is a file name, not an address
FILE_ENDINGS = ("png", "jpg", "jpeg", "gif", "svg", "webp", "md", "txt", "py", "js", "ts", "css", "json", "yml",
                "yaml", "lua", "xml", "as", "patch", "zip", "pak", "cfg", "ini", "log", "html")


def placeholder(name):
    return name.lower() in PLACEHOLDER_NAMES or not name.strip(".")


def mail_ok(local, domain, ending):
    domain, address = domain.lower(), (local + "@" + domain).lower()
    return (address in MAIL_OK_ADDRESSES or domain in MAIL_OK_DOMAINS
            or any(domain.endswith("." + d) for d in ("example.com", "example.org", "example.net"))
            or domain.endswith(MAIL_OK_ENDINGS) or ending.lower() in FILE_ENDINGS)


def personal_folders(line):
    """The personal folder paths in a line, as the text that was matched."""
    windows = list(WINDOWS_FOLDER.finditer(line))
    found = [m.group(0) for m in windows if not placeholder(m.group(1))]
    for m in UNIX_FOLDER.finditer(line):
        if any(w.start() <= m.start() < w.end() for w in windows):
            continue   # the tail of C:/Users/name, already counted
        before = line[:m.start()].split()[-1:] if line[:m.start()] and not line[m.start() - 1].isspace() else []
        if not placeholder(m.group(1)) and not (before and WEB_BEFORE.search(before[0])):
            found.append(m.group(0))
    found += [m.group(0) for m in TILDE_FOLDER.finditer(line) if not placeholder(m.group(1))]
    return found


def check_privacy(root, tracked):
    problems = []
    for rel in tracked.regular:
        if is_picture(rel):
            continue   # the files check refuses pictures that carry camera or program data
        text = as_text(tracked.read(rel))
        if text is None:
            continue   # the files check reports a file that is not text
        for n, line in enumerate(text.splitlines(), 1):
            if len(line) > MAX_TEXT_LINE:
                continue   # refused by the files check; not searched, a huge line would take minutes
            for hit in personal_folders(line):
                problems.append(f"{rel}:{n}: a personal folder path ({show(hit)})")
            for m in MAIL.finditer(line):
                if not mail_ok(m.group(1), m.group(2), m.group(3)):
                    problems.append(f"{rel}:{n}: an e-mail address ({show(m.group(0))})")
            for m in MAIL_SPELT.finditer(line):
                problems.append(f"{rel}:{n}: an e-mail address ({show(m.group(0))})")
    return problems


CHECKS = (("files", check_files), ("patches", check_patches), ("versions", check_versions),
          ("text", check_text), ("privacy", check_privacy))


def run(root, only=None, tracked=None):
    """All problems found, as (check name, message) pairs, and the number of tracked files.

    The files are those git tracks in the checkout <root>, or the list given as <tracked>
    (a TrackedAt reads a commit without checking it out).
    """
    if tracked is None:
        tracked = Tracked(root)
    problems = []
    if not tracked.all:
        problems.append(("files", "git tracks no files here; an empty list must not count as a pass"))
    for name, fn in CHECKS:
        if only is not None and name not in only:
            continue
        try:
            problems += [(name, p) for p in fn(root, tracked)]
        except Exception as e:   # a check that falls over must fail the run, with a line a person can read
            problems.append((name, f"the check could not finish: {type(e).__name__}: {show(e)}"))
    return problems, len(tracked.all)


def unchanged_since(root, rev, paths):
    """Problems if any of the paths (files or folders) differs between commit <rev> and the files
    tracked now. It compares what git stores (mode and content id), not files on disk, so nothing
    a checkout does to a file on the way out can hide a change."""
    tracked = Tracked(root)
    before = tree_entries(root, rev)
    now = {p: (tracked.modes[p], tracked.blobs[p]) for p in tracked.all}
    return differences(before, now, paths)


def changed_between(repo, before_rev, after_rev, paths):
    """The same comparison between two commits, neither of them checked out."""
    return differences(tree_entries(repo, before_rev), tree_entries(repo, after_rev), paths)


def differences(before, now, paths):
    problems = []
    for path in paths:
        prefix = path.rstrip("/") + "/"
        a = {p for p in now if p == path or p.startswith(prefix)}
        b = {p for p in before if p == path or p.startswith(prefix)}
        if not a and not b:
            problems.append(f"{show(path)}: nothing by that name, then or now; a guard on nothing guards nothing")
        for rel in sorted(a | b):
            if rel not in b:
                problems.append(f"{show(rel)}: added")
            elif rel not in a:
                problems.append(f"{show(rel)}: removed")
            elif now[rel] != before[rel]:
                problems.append(f"{show(rel)}: changed")
    return problems


def main(argv):
    try:
        return command(argv)
    except NotACheckout as e:
        print(f"cannot check: {show(e)}")
        return 2


def command(argv):
    root, only, rev, paths = ROOT, None, None, []
    args = list(argv)
    names = [name for name, _fn in CHECKS]
    while args:
        arg = args.pop(0)
        if arg == "--root" and args:
            root = os.path.abspath(args.pop(0))
        elif arg == "--only" and args:
            only = [n for n in args.pop(0).split(",") if n]
        elif arg == "--unchanged-since" and len(args) >= 2:
            rev, paths, args = args[0], args[1:], []
        else:
            print(f"unknown or incomplete option: {show(arg)}")
            print(__doc__)
            return 2
    if only is not None and (not only or any(n not in names for n in only)):
        print(f"--only takes one or more of: {', '.join(names)}")
        return 2
    if rev is not None:
        if only is not None:
            print("--unchanged-since and --only do not go together")
            return 2
        problems = unchanged_since(root, rev, paths)
        for p in problems:
            print(f"[unchanged] {p}")
        if problems:
            print()
            print("A pull request from a fork may not change the checks themselves. "
                  "Ask a maintainer to make this change.")
            return 1
        print(f"Unchanged since {rev}: {', '.join(paths)}")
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
