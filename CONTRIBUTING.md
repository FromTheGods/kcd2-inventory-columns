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

   Functions and variables that are wholly ours are not in the patches at all. They are plain
   files under `src/ours/`, tracked and edited directly, and the build puts each one into the
   game's script at a marker line the patch leaves there (`/*XS_OURS:list/planner.as*/`). A patch
   therefore holds little more than the marker lines and the lines where the game's own functions
   call ours. Nothing of the game's goes into `src/ours/`.

## What the automatic checks do

One workflow, `.github/workflows/check.yml`, runs on every pull request and on every push to
`main`. Its jobs `check`, `windows` and `lua` run your pull request's own copy of:

- **Repository checks** (`tools/scripts/check_repo.py`):
  - *files*: only the folders, file types and file names this repository uses; pictures must be
    real pictures with no camera data, and everything else plain UTF-8 text with no very long
    lines; no links, no submodules, no `.gitattributes`, nothing over 1 MB. A file under
    `src/ours/` may hold, at its top level, only functions and variables with our names
    (`Xs...`, `fc_xs...`, `g_Xs...`; in a class members file `Xs...`, `XS_...`, `X<Name>`), so a
    game function pasted there by mistake is refused. This is a tripwire, not a guard: it does
    not judge what the lines inside a function do.
  - *patches*: every patch is sound without the game file (hunks in order, inside the file, line
    counts add up), aims at a file the build knows, and the game lines taken out by all patches
    together stay under a small limit. The marker lines in the patches must name exactly the
    files tracked under `src/ours/`, each once (the `et/` patches, a second build, are counted apart). (A new file there that you have not yet added to
    git fails this check until you do.)
  - *versions*: `VERSION` and `GAME_VERSION` in `build.py` agree with the readme and the patch tool.
  - *text*: our XML is well formed, our Python compiles.
  - *privacy*: no personal folder paths (`C:\Users\<name>`, `/Users/<name>`, `/home/<name>`) and
    no e-mail addresses in tracked text. When you need an example path, write the name as
    `<you>`.
- **Tests** (`tests/`): the patch tools on made-up files, and the checks themselves on bad input.
- **Auto equip tests** (`tests/planner/`, run with Node): the mod's own code from `src/ours/`,
  run against a fake game. See "The auto equip tests" below.
- The same on **Windows**, and the **Lua syntax** of the mod's script.

**The maintainer's check.** The checks above are your pull request's own copy, and a pull request
could edit them. So before anything is merged, a maintainer runs `main`'s copy of the *files*,
*privacy* and *patches* rules over your pull request on their own machine
(`tools/scripts/review_pr.py`). It reads your files straight out of git's store: nothing of your
pull request is checked out, run or built. From a pull request that comes from a fork it also
refuses changes to code a maintainer would end up running: the checks, the tests, the tools and
the build script (`.github/`, `tests/`, `tools/`, `build.py`). If you want to improve those, open
an issue or ask a maintainer to carry the change.

Your pull request needs to be free of merge conflicts with `main` for that check to work.

Run the checks yourself before you push:

    python -I tools/scripts/check_repo.py
    python -I -m unittest discover -s tests
    node tests/planner/run.mjs

The last one needs Node (18 or newer) and nothing else: no `npm install`, no packages.

## What the checks cannot do

- **They cannot tell whose words a line is.** A patch's added lines, a paragraph in the docs or a
  picture could still be game material. A person reads every pull request for that.
- **They cannot build the mod or start the game**, because that needs the game's files. A green
  check does not mean a change works. Say in your pull request what you tried, on which game
  version and store.

## Making a change to the screens

1. Set up `vanilla/` from your own copy of the game and rebuild `src/` (see "Build it yourself"
   in the README). The patches fit game version 1.5.6 exported with FFDec 26.6.0, exactly.
2. Make the change. `docs/NOTES.md` explains how the pieces fit and lists the traps (the
   decompiler has a few).
   - **Our own functions** are in `src/ours/`: edit them there, like any source file. To add a
     file, put it under `src/ours/<screen>/` and add its marker line
     (`/*XS_OURS:<screen>/<file>.as*/`) to the game script under `src/` where the code should go.
     Name everything of ours `Xs...`, `fc_xs...` or `g_Xs...`.
   - **Lines inside a game function** (a call to one of ours, a changed number) are edited in the
     rebuilt game scripts under `src/list/`, `src/transfer/`, `src/character/` and `src/shared/`.
     Do not copy a built script from `build/` back into `src/`: it has our code spliced in, and
     `make_patches.py` refuses it.
3. If the change is to auto equip, run `node tests/planner/run.mjs`, and add a test for it.
4. Build with `python -I build.py --install` and try it in game.
5. Run `python -I tools/scripts/make_patches.py` to refresh `patches/`. It first checks that the
   marker lines and the files under `src/ours/` fit together.
6. Commit the changed patch files and the files under `src/ours/`. The edited game scripts under
   `src/` and everything in `vanilla/` stay on your machine (`.gitignore` keeps them out). The
   three folders under `src/` that are entirely ours, `src/ours/`, `src/lua/` and
   `src/localization/`, are tracked and edited directly.

## The auto equip tests

`tests/planner/` runs the mod's ActionScript from `src/ours/` under Node, with a fake game in
place of the real one. The code the decompiler writes is close enough to JavaScript to run as it
is; `as2.mjs` loads it and lists the few things it has to do to it, and what stays different
from the game.

    node tests/planner/run.mjs                      every test file
    node --test tests/planner/job.test.mjs          one file

- `fakegame.mjs` is the fake game: an inventory, three outfits, a clock that moves only when a
  test moves it, the double-click that puts a piece on or takes it off, and the Lua script's
  answers. Its rules for a double-click are the ones `docs/NOTES.md` describes, and a test can
  switch them: a first try that fails, a piece that is always refused, two pieces that take each
  other off, leg armour with feet, the game's totals with a bonus, the cap of 30, or a deliberate
  disagreement with the mod's own sum.
- `fixtures/small.txt` and `fixtures/large.txt` are the inventories the tests run on. They are
  **made up from end to end**: the names, every number, the body's subparts and what each kind
  of clothing covers. Only the shape is the game's. Rule 1 holds here too: nothing of the game's
  goes under `tests/`, and a real inventory is the game's data (item names, their numbers, rows
  of its tables). When a test needs a case, add a made-up piece or change a number in the test.
- **Your own inventory, on your own machine.** The fixtures are written in the format of the
  console command `xs_dump`, so a real dump can be used the same way, without ever being
  committed:
  1. In the game, open the inventory, open the console and type `xs_dump`. The mod writes every
     piece auto equip can choose from to `kcd.log`, one line each starting `dump`.
  2. Copy `kcd.log`, or just those lines, to `build/dumps/<any name>.txt`. Git ignores `build/`.
  3. Run `node tests/planner/run.mjs`. `local.test.mjs` runs on every file in that folder: the
     readings in `docs/NOTES.md`, every goal on every outfit, the planner's own rules on random
     parts of it. With no such file it registers no tests, which is how it runs on GitHub.

  To try one case on a real inventory, `parseDump(text)` in `fixture.mjs` reads any dump and
  `createGame(fixture, options)` in `fakegame.mjs` plays it. Keep such a test under `build/`.
- **A passing test shows the mod's logic holds together under the fake game's rules. It does not
  show that the game follows those rules.** The tests do not replace trying a change in game.
- If a test shows a defect you are not fixing now, do not bend the test. Wrap it in
  `expectedFailure(name, what is wrong, body)` from `expect.mjs`: it passes while the defect is
  there, prints it, and fails on the day the defect is gone, so the mark comes off.

## For maintainers

- Merge by **squashing**. The checks look at the files a pull request ends with, not at every
  commit on the way, so a file added and removed again must not reach `main`'s history.
- Before merging a change to `patches/`, `src/ours/` or `src/lua/`: read the added lines, then
  build and try it in game. **Read first, run second:** `node tests/planner/run.mjs` runs the
  files in `src/ours/` as code on your machine (Node's `vm` is not a sandbox), so the tests are
  not a safe way to look at a stranger's change. `review_pr.py` lists such files as
  `[mod code]`. Build with **`main`'s copy of `build.py` and `tools/`** plus the pull
  request's `patches/`, `src/ours/` and `src/lua/` only. Do not run a stranger's build scripts on
  your own machine.
- **Before merging any pull request**, from a checkout of `main` that is up to date with GitHub:
  `python -I tools/scripts/review_pr.py <number>`. Merge only if it finds nothing (exit code 0;
  2 means "could not check", never a pass), and merge with the command it prints, which names
  the commit it judged so GitHub refuses if the pull request has moved. It works out by itself
  whether the pull request is a branch of this repository or a stranger's. GitHub does not
  enforce this step; it is on you.
- `check`, `windows` and `lua` are meant to be required checks on `main`, with squash as the only
  merge method (repository settings).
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
