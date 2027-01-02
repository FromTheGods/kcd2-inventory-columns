# When the game updates

This is the procedure for bringing the mod back after Kingdom Come: Deliverance II is patched
past the version the mod is locked to (`GAME_VERSION` in `build.py`, now 1.5.6). Every step is
taken from the repository's own files. **The procedure has not yet been run end to end on a real
game update.** "Not rehearsed" and "check this" mark what nobody has tried. Run every command
from the repository's top folder.

## 1. How you know an update happened

1. The mod turns itself off. `build.py` writes `<kcd_version>1.5.6*</kcd_version>` into
   `mod.manifest`, so the game loads the mod only on 1.5.6 "and its hotfix letters" (comment in
   `build.py`). Nothing breaks; the inventory just looks normal again.
2. The game's version is at the bottom right of the main menu. Compare it with `GAME_VERSION`.
3. A player report says the columns are gone or the mod "does not show up", on a game version
   above 1.5.6. Ask for the game version and the store, as the bug report template does.
4. Rule out the other cause: a `mod_order.txt` in the mods folder makes the game load only the
   mods listed in it. In `kcd.log` the lines starting with `[Mod]` say what the game found.
   What it writes when it refuses a mod for its version is not recorded: check this.
5. A hotfix that only adds a letter does not switch the mod off. Sections 2 and 3 show whether
   it changed our files: if every patch still fits, it did not. Not rehearsed.

## 2. Get the new game files into `vanilla/`

The source is README.md, "Build it yourself". You need the updated game, Python 3, Java on
PATH, and JPEXS Free Flash Decompiler (FFDec) **26.6.0** unpacked into `tools/ffdec/`. Keep
FFDec at 26.6.0, so that the game is the only thing that changed.

1. Move the old `vanilla/` out of the repository and keep it for section 4. Do not rename it
   inside the repository: `.gitignore` covers only `/vanilla/`. Leave `src/` as it is.
2. Fill a new `vanilla/` from the game's paks, as the README lists (pak folder in brackets):
   - `vanilla/ui/` (`Libs/UI/`): `ApseInventoryList.gfx`, `ItemTransfer.gfx`, `ApseCharacter.gfx`.
   - `vanilla/uielements/` (`Libs/UI/UIElements/`): `ApseInventoryList.xml`, `ApseCharacter.xml`.
   - `vanilla/tables/` (`Libs/Tables/`): what `gen_stats.py` reads, all in the one folder:
     every `item*.xml`, plus `equipment_slot.xml`, `body_layer.xml`, `body_subpart.xml`,
     `armor_archetype2body_subpart.xml` and `CharacterComponent.xml`.
3. Which pak holds each file, and the tool that opens a pak, are not written down: check this.
4. Export each screen's scripts into `vanilla/as/<ScreenName>/scripts/` with FFDec
   (`-format script:as -export script`). The call, as `apply_patches.py` and `build.py` have it:

       java -jar tools/ffdec/ffdec.jar -cli -format script:as -export script <dir> <gfx>

   with `<dir>` = `vanilla/as/<ScreenName>` and `<gfx>` = `vanilla/ui/<ScreenName>.gfx`; FFDec
   makes `scripts` inside. Typed by hand: not rehearsed. The FFDec menu path is not recorded.

## 3. Apply the patches

1. Run:

       python -I tools/scripts/apply_patches.py vanilla patches src

2. Each patch records the SHA-256 of the exact vanilla file it was made from. That hash is
   checked before anything else. One changed byte and the patch is refused; nothing is "nearly".
3. On a mismatch it prints, for each patch that fails:

       ERROR: <patch>: the vanilla file <file> is not the one this patch was made from.
           expected SHA-256 <hash> (<n> bytes)
           found    SHA-256 <hash> (<n> bytes)
           Most likely a different game version, or a different decompiler version or settings.

   then `N of M patches failed. Nothing was written.`, and it exits with code 1.
4. It tries all eight patches before it stops, so the errors are the list of our game files that
   changed. The other patches still fit, but their files are not written either.
5. `--force` only lets it overwrite a file in `src/` that has other content. It does not skip
   the hash check. If all eight print `ok`, the update did not touch our files: go to section 5.

## 4. A patch that no longer fits

Do this for each file in the error list (two of the eight are XML; same method). Not rehearsed.

Since 2026-12-07 this is a small job. Almost all of our code sits in files of its own under
`src/ours/` and never touches a game file, so a game update cannot break it. A patch now holds
only the marker lines that say where each of our files goes (`/*XS_OURS:list/planner.as*/`) and
the few lines where the game's own functions call ours: 93 added lines over all patches, where
it was 2,339. Moving a patch means putting those few lines back in the new game file. What can
still break is what our code *uses* of the game's (`g_Data`, `g_CurrentOutfit`, `InvEnum`,
`onDoubleClicked`, the list's row fields): section 6 and `node tests/planner/run.mjs` show that.

1. Open the old patch in `patches/`, the old vanilla file (moved out in section 2) and the new
   vanilla file. `MAPPING` in `make_patches.py` pairs each `src/` file with its vanilla file.
2. Read the patch as the list of our changes. `@ -A,B +C,D` means: at line A of the **old**
   vanilla file, B game lines (`-`) come out and D of ours (`+`) go in (see `apply_patches.py`).
3. Move the old `src/` file out of the repository and copy the new vanilla file to its place in
   `src/`. Leave no spare copies in `src/`: `make_patches.py` stops on a file it does not know.
4. For each hunk, find the same place in the new file. Line numbers will have moved, so look at
   the old vanilla file around line A and search the new file for that code. Take out the `-`
   lines, put in the `+` lines. If the game changed the code there, our change may need
   rewriting, not only moving; `docs/NOTES.md` says what each piece is for. A marker line goes
   between two functions (frame code) or inside the class body (a `.members.as` file); the
   build stops if a marker names a file that is not in `src/ours/`, or a file there has no
   marker. `InventoryItem.members.as` must hold `/*XS_DATA*/` exactly once, or the build stops.
5. The three shared classes are patched against the `ApseInventoryList` copy and built into both
   list screens. `make_patches.py` prints a `note` on whether the `ItemTransfer` copy is the
   same. If the update made the two differ in real code, check this before going on.
6. Set `GAME_VERSION` in `tools/scripts/make_patches.py` to the new version (it goes into every
   patch header), then regenerate all the patches:

       python -I tools/scripts/make_patches.py

   It writes `patches/`, reads each one back and fails unless it rebuilds the `src/` file exactly.
7. Read the table it prints. The `- game` column counts the game's own lines carried in the
   patches; `check_repo.py` allows 25 lines and 2000 bytes over all patches together.
8. Run the command from section 3 again. Every line should say `already there, identical`.

## 5. Regenerate the item table

1. The columns read a table made from the game's item tables, which an update may change. Copy
   the old `src/generated/stats_report.txt` out of the repository, to compare with.
2. Run the README's command with `src/generated/stats_report.txt` added as a third argument
   (the report is optional and the README leaves it out):

       python -I tools/scripts/gen_stats.py vanilla/tables src/generated/XsData.snippet

3. The report gives the item rows read, unique keys, rows written, keys with more than one stat
   set, the importance total and items per slot, then lists the keys with more than one set.
4. Compare with the old report. A small rise in rows and keys is new items; a large fall means
   a table changed shape. A jump in `(no slot found)` means the chain of tables that finds a
   slot broke. `importance total` was 42 on 1.5.6; if it changed, the outfit rules in
   `docs/NOTES.md`, measured against 42, need measuring again in game.
5. `gen_stats.py` has game facts written into it (hoods go to slot `23`; body parts 1 to 6 are
   the human body; three test item files are skipped). Check those if the report looks wrong.

## 6. Build, install to a test copy, check in game

1. Set `GAME_VERSION` in `build.py` to the new version now, as the main menu shows it. The
   manifest carries it, so a build that still says 1.5.6 is switched off by the new game.
2. Build with `python -I build.py`. Each screen prints `N scripts replaced, all other scripts
   unchanged`. `scripts I did not touch changed: [...]` stops the build; see section 9.
3. Install with `python -I build.py --install`: it copies the mod to
   `Documents\kingdomcome_mods\inventory_columns` (PC Game Pass). For Steam, Epic or GOG, put
   `build\mod\inventory_columns` in `<game folder>\Mods\` by hand. Remove any other copy first.
   On a Steam copy subscribed to the Workshop item (done 2026-12-07): with the game closed, keep
   a copy of `steamapps\workshop\content\1771300\3852185579\Data\inventory_columns.pak`, put
   the new pak in its place, test, then put the released pak back. The pak is locked while the
   game runs, so check the game's process is gone first.
4. Start the game (a mod's files load only at game start, so restart after every build). Check:
   - The columns show: seven, with their icons, on every tab, one dividing line each. Compare
     a few numbers with the item panel (the display rules were fitted on 1.5.6).
   - Sorting works: click a column's icon to sort, click again to flip. Try all seven.
   - F6, F7, F8, F9 and F10, one at a time: each must finish with a status line. F6 and F9 also
     pick a weapon; press E when the game asks for the slot.
   - In the console (`~`), with the inventory open: `xs_test_restore` (start from an outfit under
     30 charisma) must end "kept yours, none better" with every number back, and `xs_dump` must
     write its `dump` lines to the log.
   - Bottom bar: three outfit shields, each with a goal icon; a click changes the goal. Hover
     text on buttons and shields reads as words, with no `@` before each word.
   - Trader screen: the wide list with all seven columns. Chest or loot screen: one extra
     column; a click on its icon steps to the next number and sorts by the one showing.
   - Whatever the update added to these three screens still works. Read the game's patch notes.
5. Read the `[InventoryColumns]` lines in `kcd.log`. At load the script writes a `command ...
   ok=true` and a `bind ... ok=true` line per key, then `[InventoryColumns] loaded`. Each auto
   equip run writes the totals before, the plan slot by slot, refusals, totals after, verdict.
6. `kcd.log` is in the game folder (Steam, Epic, GOG). For the Game Pass copy `docs/NOTES.md`
   gives `Content\%user%\logbackups\kcd Build(0) <date>.log`, written when the next run starts.

## 7. Version numbers

1. `build.py`: `GAME_VERSION` (done in section 6) and `VERSION` (a plain number like 0.10.0).
   `tools/scripts/make_patches.py`: `GAME_VERSION` (done in section 4).
2. `dist-src/README.txt`: `(version X)` on line 1; "game version X" on line 2 and under GOOD TO
   KNOW; a new `NEW IN X` block above the others.
3. Run `python -I tools/scripts/check_repo.py`. Its *versions* check holds `VERSION` against
   line 1 of that readme, `GAME_VERSION` against "game version X" in it and `make_patches.py`.
4. No check reads these; change them by hand: `README.md` (three places), `CONTRIBUTING.md`,
   the "Built for" line of `docs/NOTES.md`, and both files in `publish/`.

## 8. Release order

1. Pull request first, as in "How a change gets in" in `docs/NOTES.md`: branch from `main`, run
   `python -I tools/scripts/check_repo.py` and `python -I -m unittest discover -s tests`, push,
   open it, wait for `check`, `windows` and `lua`. Use a branch in this repository, not a fork
   (the change touches `build.py` and `tools/`). Commit no game files and no build output.
2. From an up-to-date checkout of `main` run `python -I tools/scripts/review_pr.py <number>`.
   Merge only on exit code 0, with the squash command it prints.
3. Make the zip after the merge, from `main`: `python -I build.py --dist` writes
   `dist/InventoryColumns-<version>.zip`.
4. Nexus second (done this way for 0.11.0, 2026-12-06). On the mod's page: Manage, the Files
   step, "Update existing file" on the main file, give it the zip, set the version, tick
   "Update mod version to match", paste the changelog, "Save file". Then the description: "View
   source", replace everything with the DESCRIPTION field of `publish/nexus-page.txt`, switch
   back, Save. Seen on 0.14.0 (2026-12-26): the changelog box takes one line per entry and
   makes the list itself, so leave the dashes off; a file's own description holds 255
   characters and cuts the rest without a word; the same "Update" is pressed on the Engine
   Tweaks file, with its zip, its version and its description naming the new version.
   Seen on 0.15.0 (2027-01-02): type that description with real keys. Set by a script it shows
   in the form, but the old text is saved. Read the public Files tab afterwards.
5. Steam Workshop third (done this way for 0.11.0). Copy `build\mod\inventory_columns` to
   `dist\workshop\inventory_columns` by hand; no script fills it. Start
   `SteamWorkshopUploader.exe` from its own folder in the KCD2 Modding Tools
   (`steamapps\common\KCD2Mod\Tools\SteamWorkshopUploader`); the item is already selected. It
   shows the description stripped, and uploading that would wipe the page, so paste the whole
   DESCRIPTION field back from `publish/steam-workshop-page.txt`, give the folder and the cover
   picture, press Upload. The first press can do nothing: press again, then check on Steam that
   there is still one item. The uploader has no field for a change note (seen 2026-12-24,
   0.12.0): add it afterwards on the item's page on the Steam site, under "Change Notes". The
   uploader also takes real mouse and keyboard input only, so an assistant driving it needs
   control of the whole screen, not of a window in the background. Then run the file's "BEFORE IT GOES PUBLIC"
   list on the Steam copy: let Steam fetch the update and test from the real subscription.
6. Keep the two page files in step. They share the description text, so a change to one goes
   into the other, in the same pull request, before anything is pasted to either site.

## 9. What usually breaks (from the traps in `docs/NOTES.md`)

- A stale screen file breaks whatever the update added to that screen. That is why the edits
  are carried over to the new files and an old `.gfx` is never reused.
- Only scripts that round-trip cleanly can be imported; `InvEnum.as` and `TextExtension.as` do
  not. An update could add to that group. The build's check on untouched scripts would name
  it; that check ignores only `var Name;` member lines.
- `importScript` replaces scripts. It cannot add a class, so new code goes in classes that exist.
- FFDec compiles `x = undefined;` on a local as a bare `x;`, and `!(a >= b)` behaves as
  `a < b`. Keep our sentinels and helpers as they are when you move our lines.
- Never ship the script in `Scripts/Startup` (the game crashes at launch). Flash key events
  never reach the list: keys go through the script's `bind`, tooltips are localisation keys.
- Trader, chest and loot screens had little testing: there is no firm "before" to compare with.

## Open questions

- The version lock is known only from the comment in `build.py`, which also says to change
  `GAME_VERSION` "only after rebuilding from new files". Section 6 changes it before the test
  build, or the game would not load that build. What a lettered hotfix changes is untested.
- No file names the paks, the pak tool, or the FFDec settings used for the 1.5.6 export.
- Five pieces named "Riding boots - high" (`LegsPadded05`, archetype 106
  `LegsClothTrousersLong_withFeet`) sit in the hose slot and cover the boot body parts. Auto
  equip treats them like leg armour with feet: no shoes with them. That follows the tables; it
  was not tried in game because neither test save owns one.
- README.md says the tables are "listed at the top of" `gen_stats.py`; the code is the real
  list. README.md says `Libs/Tables/`, `docs/NOTES.md` says `Libs/Tables/item/` for item files.
  The `gen_stats.py` header cites "README" for a section that is in `docs/NOTES.md`.
- NOTES says 29 keys cannot be told apart; the report's "more than one stat set" count is larger.
- Log place: on Steam `kcd.log` is in the game folder and is written as the game runs (seen
  2026-12-06). For Game Pass `docs/NOTES.md` gives a `logbackups` file. Epic and GOG: not seen.
