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

**`guard`** (`.github/workflows/guard.yml`) is the part a pull request cannot change. It runs
from the `main` branch, never runs anything from the pull request, and uses `main`'s copy of the
checker to apply the *files* and *privacy* rules to the pull request. For a pull request from a
fork it also applies the *patches* rules with `main`'s copy of the patch tools, and refuses
changes to `.github/` and to `tools/scripts/check_repo.py`. If you want to improve the checks or
the patch format, open an issue or ask a maintainer to carry the change.

`guard` looks at your pull request as it would be after merging, so it needs a pull request with
no merge conflicts. If it says the merge preview is not of the latest push, fix the conflict (or
wait a minute) and run it again.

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
- Never add a step to `guard.yml` that runs, installs or imports anything from the pull request.
  The comment at the top of that file says why.
- `guard`, `check`, `windows` and `lua` are meant to be required checks on `main`, with squash as
  the only merge method. `guard` protects nothing if it is not required.
- Delete a branch once it is merged. An old branch with an older `guard.yml` is a weaker door.

## Other things worth knowing

- Keep pull requests small: one fix or one feature.
- If you bump the mod's version, change `VERSION` in `build.py` and the first line of
  `dist-src/README.txt` together. The checks compare them.
- If an AI assistant wrote part of your change, say so in the pull request. Most of this mod was
  written that way and its Nexus page says so.
- By contributing you agree your work is released under the MIT licence in `LICENSE`.
- This is an unofficial fan project, not affiliated with Warhorse Studios, Deep Silver or PLAION.
