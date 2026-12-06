# Contributing

Bug reports and pull requests are welcome. Please read the two rules first; they are the reason
this repository looks the way it does.

## The two rules

1. **No game files, ever.** Nothing extracted from Kingdom Come: Deliverance II goes in here: no
   `.gfx` or `.pak` files, no decompiled scripts, no data tables, nothing generated from them,
   under any name or in any folder. They belong to Warhorse Studios. A pull request that adds any
   is closed.
2. **Edits to the game's scripts travel as patches.** The mod changes three of the game's screens.
   Our changes to them live in `patches/` as "add these lines, take out those" files, made by
   `tools/scripts/make_patches.py`. Do not paste game code into a patch, and keep the game lines
   you replace to the few you must.

## What the automatic checks do

Two workflows run on every pull request. `check` also runs on every push to `main`.

**`check`** (`.github/workflows/check.yml`) runs your pull request's own copy of:

- **Repository checks** (`tools/scripts/check_repo.py`):
  - *files*: only the folders, file types and file names this repository uses; pictures must be
    real pictures with no camera data, and everything else plain UTF-8 text with no very long
    lines; no links, no submodules, no `.gitattributes`, nothing over 1 MB.
  - *patches*: every patch is sound without the game file (hunks in order, inside the file, line
    counts add up), aims at a file the build knows, and the game lines taken out by all patches
    together stay under a small limit.
  - *versions*: `VERSION` and `GAME_VERSION` in `build.py` agree with the readme and the patch tool.
  - *text*: our XML is well formed, our Python compiles.
  - *privacy*: no personal folder paths (`C:\Users\<name>`, `/Users/<name>`, `/home/<name>`) and
    no e-mail addresses in tracked text. When you need an example path, write the name as
    `<you>`.
- **Tests** (`tests/`): the patch tools on made-up files, and the checks themselves on bad input.
- The same on **Windows**, and the **Lua syntax** of the mod's script.

**The maintainer's check.** The checks above are your pull request's own copy, and a pull request
could edit them. So before anything is merged, a maintainer runs `main`'s copy of the *files*,
*privacy* and *patches* rules over your pull request on their own machine
(`tools/scripts/review_pr.py`). It only reads your files; it runs nothing from them. From a
stranger's pull request it also refuses changes to the checks, the tests and the patch tools
(`.github/`, `tests/`, and four scripts in `tools/scripts/`). If you want to improve those, open
an issue or ask a maintainer to carry the change.

Your pull request needs to be free of merge conflicts with `main` for that check to work.

Run the checks yourself before you push:

    python -I tools/scripts/check_repo.py
    python -I -m unittest discover -s tests

## What the checks cannot do

- **They cannot tell whose words a line is.** A patch's added lines, a paragraph in the docs or a
  picture could still be game material. A person reads every pull request for that.
- **They cannot build the mod or start the game**, because that needs the game's files. A green
  check does not mean a change works. Say in your pull request what you tried, on which game
  version and store.

## Making a change to the screens

1. Set up `vanilla/` from your own copy of the game and rebuild `src/` (see "Build it yourself"
   in the README). The patches fit game version 1.5.6 exported with FFDec 26.6.0, exactly.
2. Edit the files under `src/`. `docs/NOTES.md` explains how the pieces fit and lists the traps
   (the decompiler has a few).
3. Build with `python -I build.py --install` and try it in game.
4. Run `python -I tools/scripts/make_patches.py` to refresh `patches/`.
5. Commit the changed patch files. The edited game scripts under `src/` and everything in
   `vanilla/` stay on your machine (`.gitignore` keeps them out). The two folders under `src/`
   that are entirely ours, `src/lua/` and `src/localization/`, are tracked and edited directly.

## For maintainers

- Merge by **squashing**. The checks look at the files a pull request ends with, not at every
  commit on the way, so a file added and removed again must not reach `main`'s history.
- Before merging a change to `patches/` or `src/lua/`: read the added lines, then build and try it
  in game. Build with **`main`'s copy of `build.py` and `tools/`** plus the pull request's
  `patches/` and `src/lua/` only. Do not run a stranger's build scripts on your own machine.
- **Before merging any pull request**, from a checkout of `main`:
  `python -I tools/scripts/review_pr.py <number>` (add `--own` for your own branch). Merge only if
  it finds nothing, and check on the pull request page that the latest commit is the one it
  names. GitHub does not enforce this step; it is on you.
- `check`, `windows` and `lua` are required checks on `main`, and squash is the only merge method.
- Do not add a `pull_request_target` workflow to run that check on GitHub. GitHub blocks the event
  on public repositories by default, because a workflow of that kind that ever runs something
  from a pull request hands the repository to a stranger. This repository leaves the block on.

## Other things worth knowing

- Keep pull requests small: one fix or one feature.
- If you bump the mod's version, change `VERSION` in `build.py` and the first line of
  `dist-src/README.txt` together. The checks compare them.
- If an AI assistant wrote part of your change, say so in the pull request. Most of this mod was
  written that way and its Nexus page says so.
- By contributing you agree your work is released under the MIT licence in `LICENSE`.
- This is an unofficial fan project, not affiliated with Warhorse Studios, Deep Silver or PLAION.
