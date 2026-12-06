# Contributing

Bug reports and pull requests are welcome. Please read the two rules first; they are the reason
this repository looks the way it does.

## The two rules

1. **No game files, ever.** Nothing extracted from Kingdom Come: Deliverance II goes in here: no
   `.gfx` or `.pak` files, no decompiled scripts, no data tables, nothing generated from them.
   They belong to Warhorse Studios. A pull request that adds any is closed.
2. **Edits to the game's scripts travel as patches.** The mod changes three of the game's screens.
   Our changes to them live in `patches/` as "add these lines, take out those" files, made by
   `tools/scripts/make_patches.py`. Do not paste game code into a patch by hand, and keep the
   game lines you replace to the few you must.

## What the automatic checks do

Every pull request and every push to `main` runs `.github/workflows/check.yml`:

- **Repository checks** (`tools/scripts/check_repo.py`): no game files or build output tracked,
  no large or binary files that do not belong, every patch well formed and aimed at a known file,
  very little game text inside the patches, version numbers in step, XML well formed, Python
  compiles, no personal folder paths or e-mail addresses.
- **Tests** (`tests/`): the patch tools on made-up files, and the checks themselves on bad input.
- **Lua syntax** of the mod's script.
- The checks and tests run on Linux and on Windows.

Run them yourself before you push:

    python -I tools/scripts/check_repo.py
    python -I -m unittest discover -s tests

## What the checks cannot do

They cannot build the mod or start the game, because that needs the game's files. So a green
check does **not** mean a change works. Any change to `patches/`, `src/lua/` or the build is
built and tried in game by a maintainer before it is merged. Say in your pull request what you
tried, on which game version and store.

## Making a change to the screens

1. Set up `vanilla/` from your own copy of the game and rebuild `src/` (see "Build it yourself"
   in the README). The patches fit game version 1.5.6 exported with FFDec 26.6.0, exactly.
2. Edit the files under `src/`. `docs/NOTES.md` explains how the pieces fit and lists the traps
   (the decompiler has a few).
3. Build with `python -I build.py --install` and try it in game.
4. Run `python -I tools/scripts/make_patches.py` to refresh `patches/`.
5. Commit the changed patch files (never `src/` or `vanilla/`; `.gitignore` keeps them out).

## Other things worth knowing

- Keep pull requests small: one fix or one feature.
- If you bump the mod's version, change `VERSION` in `build.py` and the first line of
  `dist-src/README.txt` together. The checks compare them.
- If an AI assistant wrote part of your change, say so in the pull request. Most of this mod was
  written that way and its Nexus page says so.
- By contributing you agree your work is released under the MIT licence in `LICENSE`.
- This is an unofficial fan project, not affiliated with Warhorse Studios, Deep Silver or PLAION.
