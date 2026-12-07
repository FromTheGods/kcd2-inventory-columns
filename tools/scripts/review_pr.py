"""The maintainer's check of a pull request, run on the maintainer's own machine before merging.

Why this exists: the checks GitHub runs on a pull request (.github/workflows/check.yml) are the
pull request's OWN copy of the checker, so a pull request can edit them to say "all good". The
usual way to run a trusted copy on GitHub is a "pull_request_target" workflow, which GitHub
blocks on public repositories by default, for good reason. Rather than switch that protection
off, the trusted run happens here: main's copy of the checker judges the pull request.

What it does:
  1. fetches the pull request from GitHub, both as it is (refs/pull/<n>/head) and as GitHub would
     merge it (refs/pull/<n>/merge), into git's store. NO FILE of the pull request is written to
     a folder: its contents are read straight out of git's store. Nothing from the pull request
     is checked out, run, imported, installed or built.
  2. makes sure it is judging the right thing: the merge preview is of the pull request's latest
     commit, and this checkout is main at exactly the commit the pull request would merge into,
     with no edits to the checks lying around.
  3. applies main's rules to the pull request's files: files, privacy and patches (check_repo.py)
  4. lists every change the pull request makes to code a maintainer would later run or rely on:
     the checks, the tests, the tools and build.py. From a stranger that is a reason not to merge
     as it is. From a branch of this repository itself it is listed for reading.
  5. removes the names it fetched under. The fetched contents stay in git's store, unreachable
     and never pushed, until git's own clean-up removes them.

Run from a checkout of main, up to date with GitHub:

    python -I tools/scripts/review_pr.py <number>

Exit code 0 = nothing found, 1 = problems, 2 = could not be checked (never read 2 as a pass).

When it finds nothing, merge with the commit it names, so GitHub refuses if the pull request
has moved since:

    gh pr merge <number> --squash --match-head-commit <the commit it printed>

What it cannot do, so a person must: read the lines the patches and src/ours/ add (are they ours,
or pasted game code?), look at new pictures and prose, and try the change in game. When you build
a stranger's change, use main's build.py and tools with only the pull request's patches/,
src/ours/ and src/lua/. Do not run a stranger's scripts.
"""
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RULES = ("files", "privacy", "patches")
# Code a maintainer runs or relies on. A change here is listed, and from a stranger it is refused.
PINNED = (".github", "tests", "tools", "build.py")
# The mod's own code. A change here is what a pull request is for, so it is allowed, but it is
# code all the same: the planner tests run src/ours/ under Node on the machine of whoever runs
# them, and the build puts it and src/lua/ into the mod. Listed, so it is read first.
MOD_CODE = ("src/ours", "src/lua")


class ReviewError(Exception):
    pass


def load(name):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(repo, *args):
    """Run git; returns (exit code, output)."""
    done = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    return done.returncode, done.stdout.decode("utf-8", errors="replace").strip()


def review(repo, number, remote="origin", rules=RULES, pinned=PINNED, mod_code=MOD_CODE):
    """Judge pull request <number> with this checkout's checker, without checking it out.

    Returns dict(head, base, files, problems=[(rule, message)], changed=[message],
    mod_code=[message], own=bool).
    Raises ReviewError when it cannot be sure what it would be judging.
    """
    cr = load("check_repo")
    if not (isinstance(number, (int, str)) and str(number).isascii() and str(number).isdigit()):
        raise ReviewError(f"not a pull request number: {number!r}")
    number = str(int(number))
    merge_ref, head_ref = f"refs/review/pr-{number}-merge", f"refs/review/pr-{number}-head"
    try:
        # start from nothing, so a failed fetch can never leave an older commit to be judged
        for ref in (merge_ref, head_ref):
            git(repo, "update-ref", "-d", ref)
        code, _out = git(repo, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                         remote, f"+refs/pull/{number}/merge:{merge_ref}", f"+refs/pull/{number}/head:{head_ref}")
        _c1, merge = git(repo, "rev-parse", "--verify", "--quiet", merge_ref + "^{commit}")
        _c2, latest = git(repo, "rev-parse", "--verify", "--quiet", head_ref + "^{commit}")
        parents = git(repo, "rev-list", "--parents", "-n", "1", merge)[1].split() if merge else []
        if code != 0 or not latest or len(parents) != 3 or parents[0] != merge:
            raise ReviewError(f"could not fetch pull request {number} and its merge preview from {remote}. "
                              "It may not exist, be closed, or have a merge conflict with main.")
        _merge, base, head = parents
        if head != latest:
            raise ReviewError(f"GitHub's merge preview is of {head[:12]}, but the pull request is now at "
                              f"{latest[:12]}. The preview is still being rebuilt, or there is a merge conflict. "
                              "Try again in a minute.")
        here = git(repo, "rev-parse", "HEAD")[1]
        if here != base:
            raise ReviewError(f"this checkout is at {here[:12]}, but the pull request would merge into {base[:12]}. "
                              "Run this from main, up to date with GitHub (git switch main; git pull). If it "
                              "already is, GitHub's merge preview is older than main: open the pull request "
                              "page, wait a minute and try again.")
        dirty = git(repo, "status", "--porcelain", "--", *pinned)[1]
        if dirty:
            raise ReviewError("this checkout has uncommitted changes to the checks or tools, so the rules it "
                              "would apply are not main's:\n" + dirty)
        tracked = cr.TrackedAt(repo, merge)
        problems, count = cr.run(repo, only=list(rules), tracked=tracked)
        changed = cr.changed_between(repo, base, merge, list(pinned))
        # a folder that is in neither tree has nothing to list (unlike a pinned path, which must exist)
        before, after = cr.tree_entries(repo, base), cr.tree_entries(repo, merge)
        there = [p for p in mod_code if any(k == p or k.startswith(p + "/") for k in (*before, *after))]
        mod_changed = cr.differences(before, after, there)
        # Ours or a stranger's? Only people who can push to the repository can make a branch
        # there, so: ours if the pull request's commit is the tip of a branch on the remote.
        code, heads = git(repo, "ls-remote", "--heads", remote)
        if code != 0:
            raise ReviewError(f"could not list the branches of {remote}")
        own = head in {line.split()[0] for line in heads.splitlines() if line.strip()}
        return dict(head=head, base=base, files=count, problems=problems, changed=changed,
                    mod_code=mod_changed, own=own)
    finally:
        for ref in (merge_ref, head_ref):
            git(repo, "update-ref", "-d", ref)


def main(argv, repo=ROOT, remote="origin"):
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    number = argv[0]
    try:
        result = review(repo, number, remote=remote)
    except Exception as e:   # anything unexpected must not read as a pass
        print(f"Could not check pull request {number}: {type(e).__name__}: {e}")
        print("NOT CHECKED. Do not merge on the strength of this run.")
        return 2
    whose = "a branch of this repository" if result["own"] else "a stranger's pull request (from a fork)"
    print(f"Pull request {number}: {whose}.")
    print(f"Judged commit {result['head']} as merged into main at {result['base'][:12]} ({result['files']} files).")
    for rule, message in result["problems"]:
        print(f"[{rule}] {message}")
    for message in result["changed"]:
        print(f"[code changed] {message}")
    for message in result["mod_code"]:
        print(f"[mod code] {message}")
    print()
    bad = bool(result["problems"])
    if result["changed"] and result["own"]:
        print("It changes the checks, tests, tools or build script (listed above). Allowed for a branch of this "
              "repository; read those changes before merging.")
    if result["changed"] and not result["own"]:
        bad = True
        print("A stranger's pull request may not change the checks, tests, tools or build script: a maintainer "
              "would end up running that code. Ask for the change without them, or make that change again "
              "in a commit of your own after reading it. Do not push the stranger's commit to a branch here: "
              "that would only make this tool treat it as ours.")
    if bad:
        print("NOT OK to merge as it is.")
        return 1
    print("Nothing found by the rules (files, privacy, patches).")
    if result["mod_code"]:
        print("It changes the mod's own code (listed above as [mod code]). That is code, not data: "
              "`node tests/planner/run.mjs` runs src/ours/ on your machine, and the build puts it in the mod. "
              "The rules above do not judge it. Read every added line BEFORE you run the tests or build it.")
    print("Still yours to do: read the added patch lines and any new pictures or text, and try it in game.")
    print(f"To merge exactly what was judged:  gh pr merge {int(number)} --squash --match-head-commit {result['head']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
