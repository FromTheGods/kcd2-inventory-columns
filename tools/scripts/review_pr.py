"""The maintainer's check of a pull request, run on the maintainer's own machine before merging.

Why this exists: the checks GitHub runs on a pull request (.github/workflows/check.yml) are the
pull request's OWN copy of the checker, so a pull request can edit them to say "all good". The
usual way to run a trusted copy on GitHub is a "pull_request_target" workflow, which GitHub
blocks on public repositories by default, for good reason. Rather than switch that protection
off, the trusted run happens here: this checkout's copy of the checker (keep it on main) judges
the pull request's files.

What it does:
  1. fetches the pull request as GitHub would merge it (refs/pull/<number>/merge)
  2. writes those files into a scratch folder OUTSIDE this checkout. They are only ever read.
     Nothing from the pull request is run, imported, installed or built.
  3. applies this checkout's rules to them: files, privacy and patches (check_repo.py)
  4. says whether the pull request changes the checks themselves
  5. removes the scratch folder again

Run from a checkout of main:

    python -I tools/scripts/review_pr.py <number>           a stranger's pull request
    python -I tools/scripts/review_pr.py <number> --own     a maintainer's own branch: changes
                                                            to the checks are listed, not refused

Exit code 0 = nothing found, 1 = problems, 2 = could not be checked.

What it cannot do, so a person must: read the lines the patches add (are they ours, or pasted
game code?), look at new pictures and prose, and try the change in game. When you build a
stranger's change, use main's build.py and tools with only the pull request's patches/ and
src/lua/. Do not run a stranger's scripts.
"""
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RULES = ("files", "privacy", "patches")
# what a stranger's pull request may not change: the checks, and the tools that judge patches
PINNED = (".github", "tools/scripts/check_repo.py", "tools/scripts/review_pr.py",
          "tools/scripts/apply_patches.py", "tools/scripts/make_patches.py", "tests")


class ReviewError(Exception):
    pass


def load(name):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(repo, *args, check=True):
    # core.symlinks=false: a link in the pull request is written as a small text file, never as a link
    done = subprocess.run(["git", "-C", repo, "-c", "core.symlinks=false", "-c", "core.autocrlf=false",
                           "-c", "advice.detachedHead=false"] + list(args), capture_output=True)
    if check and done.returncode != 0:
        raise ReviewError("git " + " ".join(args[:2]) + " failed: "
                          + done.stderr.decode("utf-8", errors="replace").strip()[:300])
    return done.stdout.decode("utf-8", errors="replace").strip()


def remove_tree(path):
    def writable(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if os.path.isdir(path):
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=writable)
        else:
            shutil.rmtree(path, onerror=writable)


def review(repo, number, remote="origin", rules=RULES, pinned=PINNED):
    """Judge pull request <number> with this checkout's checker.

    Returns dict(head=..., base=..., problems=[(rule, message)], changed=[message]).
    """
    cr = load("check_repo")
    if not str(number).isdigit():
        raise ReviewError(f"not a pull request number: {number!r}")
    # Fetch into a name of our own, so a failed fetch can never leave an older pull request's
    # commit behind to be judged by mistake.
    ref = f"refs/review/pr-{number}"
    git(repo, "update-ref", "-d", ref, check=False)
    scratch = tempfile.mkdtemp(prefix="review_pr_")
    tree = os.path.join(scratch, "pr")
    try:
        fetched = subprocess.run(["git", "-C", repo, "fetch", "--quiet", "--no-tags", remote,
                                  f"+refs/pull/{number}/merge:{ref}"], capture_output=True)
        merge = git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False)
        parents = git(repo, "rev-list", "--parents", "-n", "1", merge, check=False).split() if merge else []
        if fetched.returncode != 0 or len(parents) != 3 or parents[0] != merge:
            raise ReviewError(f"could not fetch a merge preview of pull request {number} from {remote}. "
                              "It may not exist, be closed, or have a merge conflict with main.")
        _merge, base, head = parents
        git(repo, "worktree", "add", "--quiet", "--detach", tree, merge)
        problems, count = cr.run(tree, only=list(rules))
        changed = cr.unchanged_since(tree, "HEAD^1", list(pinned))
        # a pinned path that exists on neither side is not a change
        changed = [c for c in changed if "nothing by that name" not in c]
        return dict(head=head, base=base, files=count, problems=problems, changed=changed)
    finally:
        git(repo, "worktree", "remove", "--force", tree, check=False)
        git(repo, "worktree", "prune", check=False)
        git(repo, "update-ref", "-d", ref, check=False)
        remove_tree(scratch)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    if len(args) != 1 or any(f != "--own" for f in flags):
        print(__doc__)
        return 2
    own = "--own" in flags
    branch = git(ROOT, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if branch != "main":
        print(f"NOTE: this checkout is on '{branch}', not main. The rules applied are this branch's copy.")
    try:
        result = review(ROOT, args[0])
    except Exception as e:   # anything unexpected must not read as a pass
        print(f"Could not check pull request {args[0]}: {type(e).__name__}: {e}")
        return 2
    print(f"Pull request {args[0]}: judged commit {result['head'][:12]} merged into main at {result['base'][:12]} "
          f"({result['files']} files).")
    for rule, message in result["problems"]:
        print(f"[{rule}] {message}")
    for message in result["changed"]:
        print(f"[checks changed] {message}")
    bad = bool(result["problems"]) or (bool(result["changed"]) and not own)
    print()
    if result["changed"] and own:
        print("This pull request changes the checks. Fine for a maintainer's branch; read those changes.")
    if result["changed"] and not own:
        print("A stranger's pull request may not change the checks or the patch tools. "
              "If this is your own branch, run again with --own.")
    if bad:
        print("NOT OK to merge as it is.")
        return 1
    print("Nothing found by the rules (files, privacy, patches).")
    print("Still yours to do: read the added patch lines and any new pictures or text, and try it in game.")
    print("Before merging, check on the pull request page that its latest commit is still "
          f"{result['head'][:12]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
