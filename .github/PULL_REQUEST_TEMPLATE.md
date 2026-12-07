## What this changes

<!-- One or two sentences. What does a player notice? -->

## How it was tested

<!-- Game version, store (Steam / Game Pass / Epic / GOG), and what you tried in game.
     The checks here cannot build the mod, so this part matters. -->

## Checklist

- [ ] No game files are added: nothing from the game's paks, no decompiled scripts, no data tables, no `.gfx` / `.pak`.
- [ ] Edits to the game's scripts are in `patches/` only, made with `tools/scripts/make_patches.py`. Our own functions are in `src/ours/`.
- [ ] `python -I tools/scripts/check_repo.py` passes.
- [ ] `python -I -m unittest discover -s tests` passes.
- [ ] `node tests/planner/run.mjs` passes.
- [ ] If a patch or a file under `src/` changed: I built the mod and tried it in game.
- [ ] If AI wrote part of this, I say so above.
