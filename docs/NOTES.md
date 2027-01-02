# Engineering notes

How the mod is built, the rules it relies on, and the traps found on the way. Written as the work went, so it reads as a log in places.

Adds seven sortable columns to the inventory list: charisma, conspicuousness, visibility, noise,
stab, slash, blunt. Stab, slash and blunt are armour on clothing and damage on weapons.

Built for game version 1.5.6, PC Game Pass copy. Installed to `Documents\kingdomcome_mods\inventory_columns`.

## Build

    python -I build.py            build only
    python -I build.py --install  build and copy into the mods folder
    python -I build.py --dist     also make dist/InventoryColumns-<version>.zip (mod folder + dist-src/README.txt)

Needs Java on PATH. FFDec 26.6.0 is unpacked in `tools/ffdec` (not installed).

## How a change gets in

`main` is protected: nothing is pushed straight to it. Every change is a pull request, merged by
squashing once the required checks pass.

1. Cut a branch from `main`.
2. Make the change. For the screens: our own functions are edited in `src/ours/`, lines inside
   the game's functions in the rebuilt scripts under `src/`. Build with `--install`, try it in
   game, then run `python -I tools/scripts/make_patches.py` so `patches/` matches `src/`.
3. Run `python -I tools/scripts/check_repo.py`, `python -I -m unittest discover -s tests` and
   `node tests/planner/run.mjs`.
4. Push the branch and open a pull request.
5. Wait for `check`, `windows` and `lua`. Fix the cause when one fails.
6. From a checkout of `main`, up to date with GitHub, run
   `python -I tools/scripts/review_pr.py <number>`. Merge only if it exits 0.
7. Squash-merge with the command it prints (`gh pr merge <n> --squash --match-head-commit <sha>`).
   The branch deletes itself.

`check`, `windows` and `lua` run the pull request's own copy of the checks, which a pull request
could edit. Step 6 is the trusted run: `main`'s copy of the rules, on the maintainer's machine.
What each rule looks for is in `CONTRIBUTING.md`.

Because step 6 uses `main`'s rules, a change that brings a new folder or a new kind of file is
refused by it: `main` does not know the new thing yet. Do not override that. Put the rule change
in a small pull request of its own (the checks, their tests, nothing that needs the new files),
merge it, then merge `main` into the big branch and run step 6 again. Done so on 2026-12-07:
pull request 6 (the rules for `src/ours/` and the Node tests), then pull request 5.

How `review_pr.py` stays safe against a hostile pull request (found by review, 2026-12-06):

- It **never checks the pull request out**. A first version wrote the files to a scratch folder.
  On a machine with git-lfs set up, that made git run git-lfs on the stranger's files, which
  installed hooks in the maintainer's repository. On Windows two names differing only in capitals
  also overwrote each other, so one was never read. Now `check_repo.TrackedAt` reads each file
  out of git's store (`git ls-tree`, `git cat-file`).
- It refuses to run unless the merge preview is of the pull request's latest commit, the checkout
  is at the very commit the pull request would merge into, and the checks and tools have no
  uncommitted edits. Otherwise it could judge an older push, or judge with rules that are not
  `main`'s.
- It works out by itself whose pull request it is: ours only if its commit is the tip of a
  branch on GitHub. There is no switch to wave a stranger's code changes through.
- Exit code 2 means it could not check. That is never a pass.

Why step 6 is done by hand (2026-12-06): the first design had a second workflow, `guard`, on
`pull_request_target`, to do it on GitHub. It never started. GitHub blocks that event on public
repositories by default (enforced since 2026-12-02), and checking out a fork's pull request in
such a workflow needs a second opt-out on top. Rather than switch two safety defaults off, the
run moved to `review_pr.py`. Lesson kept from that: see a check pass on GitHub before making it
required. `guard` had not been made required, so it blocked nothing.

A change to code a maintainer runs (`.github/`, `tests/`, `tools/`, `build.py`) has to come from a
branch in this repository: `review_pr.py` refuses it from a stranger's pull request.

## Auto equip (build 0.4 to 0.8)

Four buttons in the list header (`xsAct0` to `xsAct3`) and keys F6 to F9 equip the best gear for a
goal into the outfit that is on: protection, charisma, stealth, balanced. F10 or "Set all 3" in the
bottom bar fills all three outfits, each with the goal picked beside its shield.

- **How an item gets equipped.** The screen focuses the row (`g_Data.FocusByKey(id)`), then one
  timer tick later raises the game's own double-click event
  (`ExternalInterface.call("onDoubleClicked", id, clientId)`). Raising the event without focusing
  first does nothing. It is a toggle, so every step re-reads the row's `OutfitPresence` bit for the
  current outfit before acting, waits up to 1.5 s for it to change, and tries an item twice at most.
- **Which slot an item takes** comes from the table (`tools/scripts/gen_stats.py`, see its header).
  Under-layers go on first: a helmet needs a padded coif, mail, plate and sleeves need a gambeson,
  leg armour needs padded hose, spurs need boots, a cap needs the padded coif slot empty.
- **All four goals** score the whole outfit. Charisma and stealth by what shows on each body part
  (see "How the game adds up an outfit"); protection by every layer's defence, counted by how much
  of each body part a piece covers (see "How the game adds up defence"); balanced mixes the two.
  Stealth never wears helmet, mail, plate, sleeves, leg armour or spurs.
- **Weapons** (protection and balanced, not in "Set all 3"): best one-hander plus best shield, or a
  longsword if its best damage type beats the one-hander by 20%. The game answers a weapon
  double-click with its own slot chooser; the job waits up to 20 s for the player to press E.
- **Skips:** gear under 10% condition, and gear whose `StrReq`/`AgiReq` is above the player's.
  Strength and agility come from the script (`player.soul:GetStatLevel("strength")`; `"str"`
  returns nil in this game).
- **The script** (`src/lua/inventory_columns.lua`) is shipped as `Scripts/mods/<modid>.lua`, the
  mod's init script. It answers the screen's `OnXsEvent` ("player", "outfitnext"), registers
  console commands `xs_equip_*` and binds F6 to F10 to them with `System.ExecuteCommand("bind ...")`.
- **Switching outfit from code:** no script call exists. The character panel (`ApseCharacter.gfx`)
  gets one added function, `fc_xsOutfitNext`, that raises its own `onOutfitClicked(OUTFIT_NEXT)`;
  the list asks the script, the script calls that function. The list learns the result from the
  game's `fc_updateOutfitFlag`.
- **Hover text** (build 0.7) comes from the mod's own text file,
  `src/localization/text__inventory_columns.xml`, shipped as `Localization/English_xml.pak` in the
  mod folder (not inside the data pak). Keys start with `ui_xs_tip_`. The game uses the English
  pak for players on other languages. The file name must end in `_<modid>.xml`.
- The custom event and functions are declared in shipped copies of
  `Libs/UI/UIElements/ApseInventoryList.xml` and `ApseCharacter.xml` (vanilla plus the added lines).

## How the game adds up an outfit (measured in game 2026-12-06, build 0.8)

A tester on Steam (level 17 character) reported that auto equip lowered his charisma. The cause: builds 0.4 to
0.7 treated charisma and stealth as an average over the pieces worn. The game does not. Measured
by taking a test character's clothes off and on one at a time and reading the player panel (about 25
readings; all fit to within rounding):

- The body is 35 **subparts** that count (`body_subpart.xml`, body parts 1 to 6, importance 1 or
  2; the importances add up to **42**). `armor_archetype2body_subpart.xml` says which subparts each
  clothing archetype covers and on which `body_layer`; `body_layer.xml` gives each layer a
  `layer_order` (underwear 1, cloth inner 2, chainmail inner 3, plate inner 4, cloth outer 5,
  chainmail outer 6, plate outer 7, decoration inner 8, decoration outer 9). On each subpart only
  the piece with the **highest layer order shows**. The `is_exclusive` flag made no difference.
- **Charisma** = sum over subparts of importance x charisma of the piece that shows there, / 42.
  Bare skin counts **0**. Seen: tunic (6) alone 3; ordinary coat (2) alone 2; coat over tunic
  still 2 (the tunic is fully hidden); ring alone 1; naked 0.
- **Conspicuousness** and **visibility** use the same sum, but bare skin counts **80** and **60**
  (panel numbers). Naked: 80 and 60. Tunic alone: 34 and 77. Coat alone: 42 and 80.
- **Noise** = sum over **every piece worn**, hidden or not, of its noise x the importance it
  covers, / 42. Gambeson alone (noise 31, covers 20): 15.
- The numbers that go in are the ones the columns show (after quality, dirt and wear).
- Weapons and the belt change none of the four.
- A hood covers chest, back and shoulders on the outermost layer. That is why a plain hood lowered
  charisma on 2026-12-05, which was misread then as proof of a plain average.

In the mod: `gen_stats.py` writes each armour row's archetype plus two tables (`XS_ARCH`,
`XS_IMP`); `InventoryItem.XsCover` and `XsImp` read them. In the list script `XsLook(want, goal)`
scores a whole outfit this way, and `XsPlanLook` climbs to the best one: it tries each candidate
(the six best per slot) and "nothing" in each slot, keeps a change only if the whole outfit scores
better, and runs from two starts (empty, and padded layers on) so armour that needs an under-layer
gets a fair try. The plan is worked out once per job (`XsJobPlan`) because it costs a moment.
Since 2026-12-13 protection and balanced go through the same climb (before, they added up
per-piece scores in `XsPlan`, now gone).

Not known: what the game does when two pieces sit on the same layer over one subpart (two rings),
and how the panel rounds charisma (several readings look rounded up, two do not).

## How it works

- The game hands each list row only a name key, an icon id, one main stat, condition, quality,
  weight and price. The extra numbers come from a table generated from the game's own
  `Libs/Tables/item/item*.xml` (`tools/scripts/gen_stats.py` -> `src/generated/XsData.snippet`).
  Rows are found by `lower(name key) ~ lower(icon id)`; weight breaks ties. 29 of 3,174 keys
  still cannot be told apart (see `src/generated/stats_report.txt`).
- Two screen files are edited. `ApseInventoryList.gfx` (player inventory and traders, 2048 wide)
  gets all seven columns. `ItemTransfer.gfx` (chests and looting, two lists of about 850 each)
  gets one column whose header steps through the seven numbers and sorts by the one showing.
- `src/shared/scripts/__Packages` holds the three classes both screens share (`InventoryItem`,
  `InventoryData`, `ItemView`); `src/list` and `src/transfer` hold each screen's main script.
  These are the game's scripts with marker lines and a few calls added; our own functions are in
  `src/ours/` (see "Our code in files of its own").
  `build.py` splices our files and the table into them, imports the scripts into a copy of the
  vanilla file with FFDec, and checks that every script it did not touch still decompiles to
  the same code (a class's `var Name;` member list is ignored: the decompiler guesses it from
  other scripts, so it can gain or lose a line without any code changing).
- Header icons are the game's own textures, loaded at run time the way the game loads item icons
  (`MovieClipLoader.loadClip("img://...")`): `Libs/UI/Textures/Icons/RPG/character_charisma_icon.dds`,
  `..._conspicuousness_...`, `..._visibility_...`, `..._noise_...` (64x64 each), and for stab, slash
  and blunt the three 64x64 cells of `Libs/UI/Textures/Apse/attack_mode.dds`, shown through a mask.
  `tools/scripts/dds_preview.py` turns such textures into PNGs to look at (needs Pillow).
- New sort ids are 16 to 29 (two per column, descending first). In the wide list the header
  buttons are `sort8` to `sort14`; in the narrow one it is one clip, `xsHead`.
- Which columns show, and whether the buttons do, is the player's choice since 0.13.0: see
  "Choosing the columns, and the buttons".

## Display rules (fitted in game, version 1.5.6)

Read off the item panel for 15 armour pieces and 2 weapons on 2026-12-05
(`tools/scripts/fit_rules.py` holds the samples). 64 of 66 numbers match; two charisma values
are off by one.

- Quality factor on defence and damage: tier I 0.59, II 0.725, III 0.86, IV 1.0 (IV and
  "no tier" are assumed, not seen). Tier icons: orange is I, grey II, gold III.
- Condition: factor `1 - 0.2 * max(0, 0.9 - condition)` on defence and damage.
- Charisma: table value x (0.45, 0.58, 0.71 for tiers I to III; 0.84 assumed for IV and no tier)
  x `(1 - 0.8 * dirt - 0.06 * blood)` x `(1 - 0.08 * max(0, 0.9 - condition))`.
- Conspicuousness and visibility: `(table + 1) * 50`. Noise: `table * 100`. None of the three
  changes with condition or dirt.
- Rounding is to nearest. The columns show the current value, the first number of the panel's
  "current/max" pair.
- Weapons show no charisma in the panel, so none is shown. A weapon whose main stat is empty
  (dagger, torch) shows no damage. Bows show nothing (their number is Power, the main stat).
  Horse tack shows only the three defence numbers.

## Wide list spacing (build 0.9)

The wide list is 2048 units; a row's usable part runs from about 228 (name) to 1850. One digit is
about 18 units wide, so "117" is 54 and "1227.9" is about 119. The outfit shield with all three
marks is about 82 wide. Positions are centres, set in `ItemView.as` (`XS_X`, `XS_NAME_WIDTH`,
`XS_EQUIP_X` and so on); the header buttons follow the same numbers. Build 0.9 moved them
(seven columns 746 to 1226, 80 apart; name 395; equip 1312; amount 1402; stat 1488; condition
1578; weight 1670; price 1790) because on a high-level character (a tester's, level 17) three and
four digit numbers touched the outfit shield, the quality mark after the name, and each other.
The spacing was checked on a low-level character, whose numbers are small; it is worked out for three
digits per column but has not been seen with them.

## Column lines and even spacing (build 0.11.0)

The faint vertical lines in the list are six unnamed copies of one clip inside
`parentList.inside`, placed for the game's own six columns (x = 1000, 1140.6, 1282, 1423, 1564,
1705; each is the left edge of a 141-wide cell). With seven more columns they cut through the
numbers and the outfit shields, and the new columns had no lines at all.

`XsLines(wide)` in the list script finds those clips (by position; they have no names), makes
seven more with `duplicateMovieClip`, and puts one at the left edge of every column
(`ItemView.XS_LINES`). With the columns switched off it would put the six back where the game
had them and hide the rest, but in this screen the columns are always on (traders use the same
wide list with all seven columns), so that path has not been seen running. `ItemView.XsRow`
calls it; it does nothing when the state has not changed.

Cells, left edge to left edge: seven new columns of 76 from 728 to 1260, outfit 100, amount 82,
main stat 82, condition 82, weight 110, price 130 (ends 1846). The numbers and header icons sit
at the cell centres (`XS_X` and the other `XS_..._X`). A header icon's click area is 76 wide to
match. Seen in game on a low-level character only.

## Auto equip checks the game's own numbers (build 0.11.0)

The outfit sums in `XsLook` are a model. On a level 18 tester's save the model said a new
charisma outfit was better (24.98 against 24.02) while the game's own number went from 30.00 to
29.41. Two things the model does not know: the game stops charisma at 30, and the total holds
more than clothes.

So for the charisma and stealth goals the job now asks the script for the game's totals before
and after. `player.soul:GetDerivedStat` answers for `"charisma"` (0 to 30), and for `"con"`,
`"vib"` and `"noi"` as fractions; the panel shows `(con + 1) * 50`, `(vib + 1) * 50` and
`noi * 100`. The script sends them to the screen as whole numbers (`XsSetStats`): charisma in
hundredths, the other three in ten-thousandths (hundredths of a fraction rounded away half a
point on the panel, so a small stealth loss went unseen).

- Charisma already 29.995 or more: nothing is changed, the status line says "already 30
  (maximum)".
- After the last piece, the job waits 300 ms, asks again and compares (`XsVerify`,
  `XsRealScore`). Worse than before: it puts back exactly what was worn at the start
  (`job.startIds`) and says "kept yours, none better".
- Dirt can take several points off charisma with nothing on screen to say so (a player asked why
  30 had become 25, 2026-12-31). So when a best charisma run ends well and a wash would give a
  point or more, the status line says "Outfit 2: charisma 25, 30 if washed" in place of the count,
  and "Set all 3" ends with that line too (`XsWashNote`). `XWash` on a row is its charisma with
  dirt and blood taken off; wear stays. The estimate is the game's own number plus what the mod's
  sum gains, stopped at 30. The log has the count, both numbers, and `washed N` on dirty pieces.
- A piece the game refuses twice is left out and the plan is made again (`XsRefused`). A first
  try often fails and the second works; only two failures count as "refused".
- When putting a piece on makes the game take off another piece the plan also wanted, the mod
  notes it and puts the second one on again (`XsPushed`). Often that is all: leg armour going on
  drops the spurs, which then go back on top. If the second piece then takes the first one off,
  the two cannot be worn together and the mod's tables did not know; the one that scores lower
  for the goal is left out and the plan is made again. This works for all four goals.
- Leg armour "with feet" (archetype `LegsPlateProtsLongFull_withFeet`, covers the boot body
  parts 53 and 59) takes the place of shoes and boots and carries spurs. The planner knows this
  (`XsFeet`, `XsFeetIn`). Tried and dropped: "two pieces clash when they cover the same body part
  at the same layer". A mail hood and a hauberk share shoulder parts at one layer and the game
  wears both, so that is not the game's rule.
- The put-back is checked too (`XsMissing`): it counts the slots that do not hold what they
  held at the start, a piece not back or a new piece left on. Any at all and the status line
  says "old outfit not fully back, N pieces differ" instead of claiming it kept the outfit.
  While putting back, a closed or unfocused inventory makes the job wait, not give up.
- The job stops if the outfit is switched under it. That is looked at first on every tick,
  before any click, so no click lands in the other outfit.

Added 2026-12-07, after a review of the 0.11.0 code and the first tests without the game:

- Legs and footwear are one choice for protection and balanced (then in `XsPlan`). A leg piece
  with feet has to beat the best plain legs and the best shoes together; before, the leg group
  was picked first and the shoes were lost without being counted. The feet rule goes by what a
  piece covers, so it also holds for the five hose-slot pieces with feet (archetype 106); that
  one was not tried in game. Since 2026-12-13 the climb does this: one move that puts footwear
  on also puts the best plain piece back where a piece with feet came off, and one that swaps a
  piece with feet for a plain one also tries the best footwear with it (`XsTry`, `XsFill`).
- Charisma and stealth: when the plan is not better than what is worn, by the mod's own sum,
  nothing is changed (`XsPlanLook`). Before, an equal plan could swap pieces for no gain.
- A piece put on three times in one run keeps coming off some way the two-piece rule does not
  see (a ring of three, say). It is left out and the plan is made again (`XsPutOn`).
- A run that reaches 60 steps says so: ", stopped at the step limit", and a log line.
- A weapon or shield is asked for once in a run, whatever came of it (`job.asked`).
- Before a second click on a piece, the job looks at the row again. A slow first click that
  showed in between is taken as done. A game slower than about 1.7 s per click still cannot be
  told from one that ignored the click.

A second review, of those changes, found four more things, fixed the same night:

- "Keep what is worn when no plan beats it" let stealth keep a worn helmet whose numbers beat a
  bare head. For stealth it is skipped while a piece stealth never wears is on.
- The step count goes up on waiting ticks too, so a run that finished its plan near step 60
  could be called "stopped at the step limit" while it only waited for the game's totals. The
  limit now applies only when there is work left over.
- One put-on could leave out two pieces: the two-piece rule and the "three times" rule in the
  same tick. `XsPushed` now says when it left a piece out, and that put-on is not counted.
- The files in `src/ours/` are code, and the planner tests run them under Node on the machine
  of whoever runs the tests. `review_pr.py` now lists a pull request's changes there and in
  `src/lua/` as `[mod code]` and says to read them before running anything. The names rule
  for those files (`splice.py`, `foreign_lines`) is a tripwire against a pasted game function,
  not a guard; four ways round it that a slip could take are closed and tested.

Known limits of the tests: the fake game changes every row in the same instant, where the game
may update a pushed-off row a tick later, and the fake stands in for the Lua script (one test
holds the two sides' scaling against each other, nothing more). The game test covers both.

All of this ran in the game on 2026-12-07 on both test saves (F6 to F10, `xs_test_restore`,
`xs_dump`), with no refusals in the log.
- No answer from the script within 800 ms: the job runs as it did before, without the check.

Every run writes lines starting `[InventoryColumns]` to `kcd.log`: the totals before, the plan
slot by slot with each piece's numbers, refusals, the totals after, the verdict. A tester's
`kcd.log` is the first thing to ask for. Since 0.12.0 each line carries the clock time, and
there are more of them: see "Logging, and reading a crash" below.

Console command `xs_test_restore` (no key) runs best charisma and then acts as if the result
were worse, to see the put-back path work. Seen working on the tester's save: every number came
back exactly.

Console command `xs_dump` (no key, added 2026-12-06) writes every piece auto equip can choose
from to the log, one line each starting `dump`: id, slot, archetype, the seven column numbers,
quality, condition, what it needs, which outfits wear it, name, and the cover and importance
rows those pieces use (`src/ours/list/dump.as`). The tests read that format
(`tests/planner/fixture.mjs`), so a tester's log, copied to `build/dumps/` on your own machine,
runs through them. A real dump is the game's data and is never committed. Run in the game on
2026-12-07: 33 pieces and their cover rows came out as the tests expect.

Still a model, not checked against the game while it runs: best protection and balanced. The
script has no call for the panel's armour rows (see "How the game adds up defence").

## How the game adds up defence (2026-12-13)

Best protection kept half plate legs and boots over Milanese plate leg armour on Anthony's save
(Steam copy, mod 0.11.1). On paper the half plate was a hair better: 88/63/24 against 87/63/22,
and boots on top. The old sum added up each piece's own numbers, so it kept them. Putting the
Milanese on by hand took the character panel's **legs row from 118/102/54 to 200/163/74**.

What the game's tables say about the pieces (`armor_archetype2body_subpart.xml`):

- Half plate legs (archetype 56) cover all eight leg subparts (thighs and shins, front and
  back), no feet. They were first taken for thighs only; they are not.
- Milanese plate leg armour (58) covers the same eight and both feet (53, 59).
- Noble boots (99) cover two shin subparts and both feet. Padded chausses (47): the eight leg
  subparts. Knight's spurs (81): the spur subpart (61) only.

The rule that fits both readings, to within 2 points on every number:

- **Every layer counts.** The padded chausses under the plates add their defence in.
- **The row adds up equipment parts.** Each subpart belongs to one equipment part
  (`body_subpart.xml`, `equipment_part_id`: head, neck, torso, waist, arms, hands, legs, feet).
  A part's defence is the defence of every piece on its subparts, averaged over the part. The
  legs row is the legs part plus the feet part, so the two feet subparts count as much as the
  eight leg subparts. A piece that covers all of one part adds its numbers once; the Milanese,
  all of the legs and all of the feet, adds them twice; the boots a quarter of the legs and all
  of the feet, 1.25 times.
- Worked out: chausses 27/36/29 (table value at their quality; not read in the panel), half
  plate 88/63/24, boots 1/3/1 x 1.25 gives 116/103/54, read 118/102/54. Chausses and the
  Milanese twice gives 201/162/73, read 200/163/74.
- Ruled out by the readings: the old sum of the pieces' numbers (no real change), one average
  over the whole leg area with layers stacked (at most 109 for the Milanese), only the outermost
  piece counting, and the weakest subpart counting (87).

Assumed, not measured. One pair of readings, of the legs row only, cannot settle these:

- Inside a part, subparts are weighted by importance (every leg and foot subpart weighs 1, so the
  readings cannot tell).
- Subparts that only a decoration layer reaches (layer order 8 or 9) count for no part: the spur
  subpart 61 and the necklace subpart 23. With the spur subpart in the feet, the feet would be
  worth half and the Milanese reading would be about 157.
- The other rows split the same way: head plus neck, torso plus waist, arms plus hands. That
  makes gloves (three hand subparts) count as much as all the arm armour. Worth a reading: take
  gloves off and on and watch the arms row.
- Stab, slash and blunt each follow the same rule (all three fit), and count the same.

In the mod: `gen_stats.py` writes a third table, `XS_PART` (subpart to equipment part, for the
subparts that count for defence). `InventoryItem.XsGuard(archetype)` turns it into one number per
archetype: how many parts' worth it covers (1 for half plate legs, 2 for the Milanese).
`XsLook` adds up stab + slash + blunt x that number for every piece worn, hidden or not. For
protection that sum is the score (the sum of the four rows); charisma is a tie-break.
**Balanced** keeps the old weights carried over to whole-outfit numbers: a third of the defence,
24 x charisma (stopped at 30, as the game does), less 2 x noise. On a full plate outfit that is
roughly 580 for defence, 360 for charisma and 120 for noise.

Not done: an after-check against the game for protection, like the one for charisma and stealth.
The rows are worked out inside the game and sent to the character screen
(`ApseCharacter.gfx`, `fc_setArmorStats` and `fc_updateArmorStats`, rows head, body, hands and
legs), not to the script, and `GetDerivedStat` has no name for them that we know of. Reading them
would mean the character screen passing them on through a new event and the script listening on
that screen. Not tried: it needs the game.

Owed in game: F6 on Anthony's save should put the Milanese on and read about 200/163/74 on the
legs row. Readings for the assumptions above would come with it.

## Our code in files of its own, and tests without the game (2026-12-06)

Until now our functions sat inside the game's decompiled scripts, which git does not track, so
they could only be read as 1,700 `+` lines of a patch. They are now plain files:

| File under `src/ours/` | What is in it |
|---|---|
| `list/planner.as` | which pieces make the best outfit: `XsLook`, `XsScore`, `XsTry`, `XsFill`, `XsClimb`, `XsPlanLook`, the weapon choice, `g_XsClash`, `g_XsNeeds` |
| `list/job.as` | the equip job (`XsEquipStep` and what it calls), the check against the game's totals, the put-back, the log, `fc_xs...`, "Set all 3" |
| `list/dump.as` | the `xs_dump` console command |
| `list/chrome.as` | header icons and sort marks, the auto equip buttons, outfit pickers, status line, column lines |
| `transfer/headers.as` | the chest and loot screen's one column header, and its stolen button |
| `transfer/all.as` | that screen's "Transfer all items", when it has to leave something out |
| `character/outfit.as` | `fc_xsOutfitNext` |
| `shared/ItemView.members.as`, `shared/InventoryItem.members.as` | the members we add to those two game classes (class members, indented as the decompiler writes them) |

- **How they get in.** The patched game script holds one line per file where it belongs,
  `/*XS_OURS:list/planner.as*/`. `build.py` replaces that line with the file's text when it
  stages the scripts (`tools/scripts/splice.py`), then puts the generated table in at the
  `XS_DATA` line as before (that line now sits in `InventoryItem.members.as`). The patches shrank
  from 2,339 added lines to under 100: the marker lines and the lines where the game's functions
  call ours.
- **Not moved:** `InventoryData.as`. Apart from three static members, our edits there are lines
  inside the game's own sort functions. Also left in the patches: the calls from game functions
  into ours, and twelve lines inside the chest screen's `UpdateSortButtons`.
- **Proof that the move changed nothing** (kept under `build/refactor/`, not tracked). The three
  `.gfx` files were built before and after. With the whole list block in one file at its old
  place, all three came out byte-identical, so the splice itself loses nothing. With the list's
  functions then sorted into files by job, `ApseCharacter.gfx` and `ItemTransfer.gfx` are still
  byte-identical; `ApseInventoryList.gfx` differs because its functions stand in another order.
  Its scripts were exported with FFDec from both builds, as ActionScript and as P-code: 62 of 63
  script files are identical, and in the main script all 110 functions are there in both, each
  with the same text and the same instructions (jump labels renumbered, since they are named
  after addresses), and the lines outside functions are the same in the same order.
- **Order of functions does not matter here** because everything outside a function in the main
  script (the game's own `Init();` and its variables) stands at the end, after all of ours.

**The tests** (`tests/planner/`, `node tests/planner/run.mjs`) load those files as JavaScript and
run them against a fake game: see `CONTRIBUTING.md`, "The auto equip tests". What they cover: all
four goals on two inventories end cleanly; charisma already 30; the check against the game's
totals, down to 0.3 of a point for stealth; the put-back, in full and when a piece is refused or
a new piece stays on; two pieces that take each other off, and three that knock each other off
in a ring; the step limit; leg armour and hose with feet, boots and spurs; weapons asked for
once; a slow game; a script that never answers; an outfit switched mid-job; "Set all 3";
`xs_dump`; the planner's own tables (`g_XsClash`, `g_XsNeeds`) on 200 random inventories; its
sum against the rules measured above, defence included; leg plates with feet against plain plates
and boots of slightly higher numbers (the case of 2026-12-13); and that no other choice of hose,
leg armour, footwear and spurs beats the protection and balanced plans.

The inventories the tests run on (`tests/planner/fixtures/`) are **made up**: names, numbers,
the body's subparts, what each kind of clothing covers. Nothing in them is the game's. Real
inventories stay on the machine, under `build/dumps/`, where `local.test.mjs` finds them and
checks the readings of this file against them (35 subparts adding up to 42, naked 80 and 60,
the padded jacket's noise of 15).

What the tests are not: the game. The fake game's rules are this file's, so a wrong belief here
passes there. And three things run differently under Node than in the game (`as2.mjs` lists
them); the one to remember is the next trap below about `<=`.

**Defects the tests found.** Fixed on 2026-12-07, and now ordinary tests:

1. *A click in the wrong outfit.* `XsEquipStep` double-clicked a row it had focused on the tick
   before, and only then looked whether the outfit was still the job's. A switch in between
   (120 ms, once per piece) let that click land in the new outfit. The outfit is now looked at
   first.
2. *"Kept yours" with a piece too many.* After a put-back, `XsMissing` counted start pieces that
   were missing but not new pieces still on. It now counts slots that do not hold what they held
   at the start, and the status line says "old outfit not fully back, N pieces differ".

3. *A slow click undone by the second try.* The job waits 1.5 s for a double-click to show, then
   counts a failed try, focuses the row again and double-clicks again one tick later. It did not
   look at the row once more, so a first click that showed in that gap (the game took 1.56 to
   1.68 s) was clicked off again and read as "refused". It now looks before the second click.

Still open, and not something a test can settle: a game slower than about 1.7 s a click cannot
be told from one that ignored the click, so every piece would be toggled twice. That is the
1.5 s wait itself. How slow the real game can get is not known; on the two test saves a click
shows well inside it.

## Logging, and reading a crash (build 0.12.0, 2026-12-23)

### Why

On 2026-12-23 the game crashed on the Steam copy with the chest screen open, 71 minutes into a
session, and a tester's game had crashed two days before. The old log lines could not say what
the mod was doing at the time: they had no clock time, nothing marked a screen opening or
closing, and an error inside the script would have left no line at all.

### What the mod writes now

Every line still starts `[InventoryColumns]`. Since 0.12.0 the script (`src/lua/inventory_columns.lua`)
puts the computer's clock time after it:

| Line | When |
|---|---|
| `HH:MM:SS loaded 0.12.0` | once, when the game loads the script. The version is written in by `build.py` (the script holds `@VERSION@`) |
| `open inventory`, `open trader`, `open list<mode>` | the list became active. `<mode>` is the game's `InvEnum.MODE_` number for a screen with no name here |
| `closed inventory` ... | the list stopped being active |
| `open chest`, `closed chest` | the chest and loot screen (`ItemTransfer`) opened or closed |
| `start goal N outfit M` | an auto equip run began (then the plan lines as before, then `done goal N: ...`) |
| `all three: start ...`, `all three: done ...`, `all three: stopped, ...` | "Set all 3" began, and how it ended |
| `outfit: asking the character panel for the next one` | "Set all 3" asked for an outfit switch |
| `ERROR in <where>: <text>` | the script caught an error of its own |

How it is wired, and why that way:

- **The clock** is the game's own `System.GetLocalOSTime()`, which gives a table: `hour`,
  `min`, `sec`, and also `mday`, `mon` (from 0), `year` (from 1900), `wday`, `yday`, `isdst`.
  The game's Lua has **no `os.date`**: its `os` holds only `time` and `clock` (seen in game
  2026-12-24, the first build wrote no times). `os.date` is still tried second, and with
  neither the lines carry no time and the `loaded` line says so. Not usable as a clock:
  `System.GetCurrTime()`, `GetCurrAsyncTime()` and `GetFrameID()` all gave 0 while the script
  loads. The game has a setting, `log_IncludeTime`, that stamps every line of the log; the mod
  does not touch it, because it would change the whole log for every player.
- **Screen lines are written only on a change.** The list calls `XsAskPlayer` every time it
  becomes active, which already raised one event (`player`) to get strength and agility. That
  event now carries the screen name (`player:inventory`), so opening costs no extra event.
  Going idle is one new event (`idle:<name>`), from one line added to the game's
  `fc_deactivate`. The script remembers which screens are open and writes nothing when one
  that is open "opens" again.
- **The chest screen needed no change.** Its element file already declares `OnOpened` and
  `OnClosed`, so the script just listens for them (`UIAction.RegisterElementListener` on
  `ItemTransfer`). Seen in game 2026-12-24: both arrive, once each per time the chest is opened
  and closed. Switching between the chest's side and the player's side inside that screen
  writes nothing.
- **Errors**: everything the game calls in the script (`OnXsEvent`, `OnXsTransferEvent`,
  `Equip`) runs inside `guard`, a `pcall` that writes `ERROR in <where>: <text>`. The game
  strips the detail from a script error: the text is only
  `scripts/mods/inventory_columns.lua:0: [Error] Lua error. Please run with -lua_storedebug 1
  to enable lua debug info.` (seen 2026-12-24, calling the missing `os.date`). So the `<where>`
  that `guard` adds is the only pointer there is; to see more, start the game with
  `-lua_storedebug 1`.
- **Few events on purpose.** Each event from a screen to the script makes script objects, and
  both crashes were in the game's script engine. A session adds two events per time a list is
  opened and closed, and nothing per frame.

What this cannot do: the script cannot write a file of its own (no `io` use anywhere in the
game's scripts), and it gets no call when the game is about to crash. A crash is found
afterwards, from the log.

### Seen in the game (2026-12-24, Steam copy, game 1.5.6)

`00:13:34 loaded 0.12.0`, then `open inventory`, a best charisma run (`start goal 1 outfit 2`
to `done goal 1`), `closed inventory`, and at an innkeeper `open trader` / `closed trader`.
The trader screen is named right, so the game sets the shop mode before it activates the
list. Switching between the two sides of the trade screen writes `closed trader` and
`open trader` in the same second: the game makes the old side idle before the new one is
active. The game's console does not run script lines (`#...`) in the released game, so
anything to try has to be built into the script.

A second, longer run the same day (one session, 14 auto equip runs, no error line, no crash):

- All four goals, "Set all 3", `xs_dump` and `xs_test_restore`, each logged from `start` to
  `done`.
- The chest by the bed in the Devil's Den, the place of the 2026-12-23 crash: `open chest` /
  `closed chest` 17 times, with items moved both ways, ten of them back to back.
- The same with a small inventory (24 pieces the mod reads, 141 weight) and with everything
  from the chest on the player (129 pieces, about 1,000 weight against a limit of 208):
  "Transfer all" both ways, then every goal and "Set all 3" on the big one.
- The save loaded twice more in the same session, with the chest and the inventory opened
  after each load.

So the crash does not come back from opening the chest, moving items, a big inventory or a
reload, each on its own, in a ten minute session started fresh. What that run did not have:
71 minutes of play, 10 saves written, and a page file nearly full.


- `tests/test_lua_script.py` runs the real script in Lua 5.1 with a made-up `System`, `UIAction`
  and `player`, and checks every line it writes: the screens, the clock, a game with no clock,
  an error inside it, a listener the game refuses. It needs a Lua 5.1 on the PATH and is skipped
  without one; the `lua` check on GitHub installs it and fails if it is missing.
- `tests/planner/logging.test.mjs` checks the screen side (which message is sent when, the
  `start` and `all three` lines) and that the script, the screen and `crash_report.py` still
  use the same words.

### How a session ended

Read the whole `kcd.log`, not just the end:

1. A line that is exactly `*ERROR` (between two `=====` lines): the game stopped itself with an
   error. The next line is the error text (printed twice, run together), then system details,
   among them `Local time is HH:MM:SS`. Every log also has those system details near the top,
   written when the game starts: only the block under the error is the time and the memory of
   the crash.
2. Else the last line holds `CSystem::Quit invoked ... exit code: 0`: a normal quit. The
   `reason:` is `C_UISaveLoad::ExitGame()` from the menu, or `WM_CLOSE` when the window was closed.
3. Else the log just stops: the game was killed, the power went, it crashed too hard to
   write, or it is still running (the tool cannot tell a running game from a dead one). No example yet (40 old logs on the test PC: 36 menu quits, 4 window closes).

`Loading lua init script for mod X` is printed for every mod, script or not. The log is flushed
as it goes: on 2026-12-23 the mod's last line was right above the error.

### The tool

`python -I tools/scripts/crash_report.py [kcd.log] [--dump file.dmp] [--report file]` prints how
the session ended, the build, the mods, the saves, and what the mod last wrote (time, screen
open, run in progress, errors it caught). `--scan <folder>` gives one line per log in a folder.
With no arguments it looks for the Steam copy's log. It has its own tests
(`tests/test_crash_report.py`) and never needs the game.

`--dump` reads the small crash dump (minidump) and `--report` the crash reporter's text (the
`.xml` or `bugsplat_*.log` a tester can send). Both give addresses inside the game, which the
tool matches against the places below.

Where the dump is: the crash reporter writes it to the Windows temp folder as
`Kingdom Come: Deliverance II<random>.dmp`. A colon cannot be in a file name, so it lands as a
hidden part (an "alternate data stream") of a file named `Kingdom Come`. The `bugsplat_*.log`
beside it gives the full name. `type` and Explorer do not show it; Python opens it by that
full name.

### The two crashes so far (game 1.5.6, build `release_1_5_1308617_856`)

Addresses are offsets into `WHGame.dll`. The crash reporter's own numbers (`MFA: WHGame!00713aca`)
are 0x1000 lower than the real offset: checked on a Windows function whose real offset is known.

| Where | What it is | Seen |
|---|---|---|
| `0x715EF0` to `0x715F58` | the game frees a script table (`CScriptTable::Release`). Counter already at "freed": it stops itself with `Attempt to Release already released script table` | 2026-12-23, Steam copy, chest screen open, on a background thread, 71 minutes in |
| `0x714A70` to `0x714C61` | the game calls a script function (Lua's `luaD_precall`) that was already freed, and reads bad memory | 2026-12-21, a tester's Steam copy, no log sent |

Both are the script engine using something after it was freed, and the two functions sit next
to each other in the game. Nothing proves the mod is the cause: of the mods on both PCs this
is the only one known to carry a script, which makes it the first suspect, no more. None of
the 40 earlier sessions on the test PC crashed. The table in `crash_report.py` (`KNOWN`) holds
these two places; add a row when a new one is understood. Addresses change with every game
build, so a row is tied to the build name.

Still to do: try to make it happen on the test PC with only this mod on, then with it off.

## Choosing the columns, and the buttons (build 0.13.0, 2026-12-24)

Two players asked for it on Nexus: one wanted fewer columns, one wanted the keys without
anything added to the screen. Both are one feature. Change nothing and the mod is as before.

**What the player has.** Two console commands, and a file to keep them in:

| Command | Does |
|---|---|
| `xs_columns charisma noise` | shows only the columns named (`charisma conspicuousness visibility noise stab slash blunt`, any order) |
| `xs_columns none` / `xs_columns all` | none of them / all seven |
| `xs_buttons off` / `xs_buttons on` | hides or shows the auto equip buttons, the outfit pickers and "Set all 3". The keys work either way, and the status line still says what a key did |
| either one with nothing after it | writes what is set to the log |

`inventory_columns.cfg` in the game's folder (beside `kcd.log`) holds those same lines; the
script has the game run it at start. A word it does not know changes nothing and writes a
plain line (`columns: "armour" is not one of: ...`), not an `ERROR in` line: `crash_report.py`
counts those as the script failing.

**Where a setting can live: what the game allows (seen in game 1.5.6, 2026-12-24).**

- The game's Lua has no `io`, and `os` has only `clock` and `time`. `System.LoadTextFile` and
  `Script.LoadScript` read only files inside paks. A script cannot read or write a loose file
  with any of these. (`loadfile` does read one from the game's folder; not used, it runs the
  file as code.) **Found a day later:** `CryAction.SaveXML` does write one. See the next section.
- `System.CreateCVar` and `System.SaveConfiguration` do not exist. `System.GetCVar` on a name
  the game does not know raises an error.
- The game reads `<mod folder>/mod.cfg` and `<game>/user.cfg` at start, **before** any mod's
  script runs, and takes only `name = value` lines for variables it already has. A command of
  ours in there is "invalid configuration line".
- `System.ExecuteCommand("exec <file>.cfg")` runs a loose file's lines as console commands: from
  the game's folder, from `%USER%/` (`Saved Games\kingdomcome2`), from a full path, and from
  inside a pak. It runs at once, and a file that is not there writes no line. This is what the
  mod uses, for the game's folder only.
- `System.AddCCommand(name, "Fn(%line)")`: the game puts everything typed after the command
  where `%line` stands, as one text in double quotes. `%1` is not replaced.

**How it reaches the screens.** The script keeps two numbers: the columns as bits (bit i is
column i, 0 charisma to 6 blunt; all seven is 127) and the buttons (1 or 0). Both screen files
have a new function, `XsSetOptions(Columns, Buttons)` (declared in
`Libs/UI/UIElements/ApseInventoryList.xml` and, new in the pak, `ItemTransfer.xml`):

- A list asks for them when the game fills it: `fc_setItems` calls `XsAskOptions`, which sends
  `onXsEvent "options"`, and the script answers that list. A trader screen is two lists and each
  asks for itself, so neither waits for the cursor. The script also answers on `player:`.
- The chest screen gets them on its `OnOpened` event.
- A command sends them to every list and chest screen at once (instance -1), so a change shows
  with the screen open.

**In the screens.**

- `ItemView.XS_MASK` is the choice. `ItemView.XsLayout(mask)` works out the wide list: the
  columns that show stand together at the right of the band, in their usual order, 76 wide
  each; the item name gets the room they leave, up to the game's own 700. All seven gives the
  numbers the mod always had (a test holds that).
- With no column at all `InventoryData.XsEnabled()` is false, and everything that hangs on it
  goes back to the game's own: the six cells and the six headers return to where the game put
  them (`XS_HOME`, `g_XsSortHome`: remembered the first time they are moved), the game's column
  lines come back, the name is 700 wide.
- A sort by a hidden column is not offered: `ItemView.XsSortShown` and `XsSkip` are used by the
  game's `SetSort`, `SortPrev` and `SortNext` (three lines in the `InventoryData` patch). A list
  sorted by a column that goes away is sorted by name.
- On the chest screen the one column steps only through the chosen columns (`XsNextShown`).

**Seen in game (Steam copy 1.5.6, 2026-12-24).** The file read at start (`columns: ...`,
`settings: ...` in the log) and the inventory opening with those columns; changes typed with
the inventory open (three columns, five, one, none, all); none looking as the game's own list;
buttons off and on, with F7 still running and its status line showing; a click on a header
sorting, and the list going back to name order when that column was hidden; the wrong word
writing its plain line; the chest screen showing a chosen column, stepping between two, none
and all; a start with no file writing only the `loaded` line. One start ran a build where only
the `options` answer could deliver the settings, and the inventory had them.

**Not seen.** A trader screen with a setting on (the two lists use the `options` answer seen on
the inventory). The Game Pass copy: its game folder is `C:\XboxGames\Kingdom Come-
Deliverance II\Content`, and whether `exec` finds the file there is not tried.

**Left as it is.** On the chest screen the hover text of the column stays the old one after a
click steps it, until the mouse leaves and comes back (it was so before this build).

## The Columns panel, and settings that last (build 0.14.0, 2026-12-25)

Asked for the day after 0.13.0: no typed commands to switch the layout, and the choice should
be permanent, "maybe in the settings page".

**What the player has.** A small button in the list's header, left of the columns (three bars),
and the key F11. Either opens a panel with eight tick boxes: the seven columns and "Auto equip
buttons". A tick changes the list at once and is kept: the next start of the game has it. With
the buttons hidden the panel's own button is hidden too, and F11 is the way back in (the status
line says so). The console commands of 0.13.0 still work and are now kept as well.

**Why not the game's Settings page (looked at in game 1.5.6).** The page is `Libs/UI/Menu.gfx`
with `Libs/UI/UIElements/Menu.xml`, and the game's program fills it (`PreparePage`,
`AddChoicesButton`, `AddChoiceOption`, `ShowPage`; it hears `OnInteractiveChoice` back). The
tables `Libs/Tables/ui/menu_pages.xml`, `menu_buttons.xml` and `menu_choices.xml` hold only ids
and texts. Which buttons a page has, and what is saved from it, is in the program, so a mod
cannot add an entry that the game keeps. The player's profile
(`Saved Games\kingdomcome2\profiles\default\attributes.xml`) holds the game's own settings, and
the scripts have no call that reads or writes it.

**Where the choice is kept: three things tried (2026-12-25, Steam copy, test-only probe mods).**

1. *In the save game.* The game's `player.lua` has `Player:OnSaveAI(save)` and `OnLoadAI`, which
   copy the table `player.AI`. A number put in `player.AI` was gone after "Save & Quit" and
   Continue. A wrapper around `OnSaveAI`, `OnLoadAI`, `OnSave` and `OnLoad` on the `Player` table
   logged no call on a save or a load: the game does not use them for the player. (It would have
   been one choice per save, too.) Dropped.
2. *What the scripts can call.* A list of every function in the game's script tables whose name
   has save, store, profile, config, write, file and the like in it. Nearly all are an entity's
   own `OnSave`. Two are not: `CryAction.SaveXML` and `CryAction.LoadXML`.
3. *Those two.* They are CryEngine's own: `CryAction.SaveXML(shapeFile, dataFile, table)` writes
   a table as a small XML file, `CryAction.LoadXML(shapeFile, dataFile)` reads it back as a
   table. The shape file says what the table holds and can be inside a pak:

       <Definition root="Settings">
         <Property name="columns" type="int"/>
         <Property name="buttons" type="int"/>
       </Definition>

   Seen in game: with the data file at `%USER%/<name>.xml` the file is written at once, to
   `Saved Games\kingdomcome2\<name>.xml`, as `<Settings columns="93" buttons="0" />`, and reads
   back as a table of numbers. `%USER%/profiles/<name>.xml` works the same. A file that is not
   there reads as nil, and neither call writes a line to the log. A bare name with no `%USER%`
   answers true and writes nothing that can be found or read back. `System.IsFileExist` says 0
   for the `%USER%` file even when it is there.

So the mod keeps its two numbers in `%USER%/inventory_columns.xml`, shaped by
`Scripts/mods/inventory_columns_settings.xml` in its pak (`SETTINGS_SHAPE` in `build.py`).
One file for the whole game, not one per save, and the Workshop copy and a manual copy share it.

**The rules in the script.**

- At start the kept file is read. Only when there is none is `inventory_columns.cfg` run: its
  commands keep what they set, so it is taken over once, and after that the kept file is what
  counts. (A player of 0.13.0 who edits the cfg later sees no change. The readme says the file
  is no longer needed.)
- A change is written when it happens, and only a change: reading, a command with nothing after
  it, and the same choice again write nothing.
- A kept file that holds something else than the mod wrote (a number out of range, a missing
  value) is left alone, said in one plain line, and the start goes on as if there were none.
- A game that will not write (no such call, or it answers false) is said once; the choice then
  lasts until the game closes, as in 0.13.0. None of these lines says `ERROR in`: nothing of
  the mod's failed.

**In the screen** (`src/ours/list/chrome.as`, the last part; `fc_xsPanel` in `job.as`).

- The panel is a clip of its own on `g_Content` (depth 9000), made the first time it is asked
  for, placed under the button. Its background is a child clip with an empty `onPress`, so a
  click on the panel does not reach the row under it. The press must not be on the panel
  itself: in this Flash a clip with a press takes the clicks of the clips inside it.
- A click on a row (`XsPanelPress`) applies the choice with the same `XsApplyOptions` the
  script's answer uses, then sends `onXsEvent "set:<columns>:<buttons>"`. The script keeps it
  and sends `XsSetOptions` to every list and chest screen; the list that sent it has the choice
  already and does nothing more.
- While auto equip runs a click is refused with a status line: a new choice draws the rows
  again, and the run is working through them.
- The panel shuts when the list stops being the active one and when the list becomes another
  screen. A trader's lists and the chest have no panel; they follow the choice.
- F11 is a function of its own, `XsPanel` (declared in `ApseInventoryList.xml`), not one more
  number for `XsEquip`. A list file from before this build has no `XsPanel` and does nothing.
  It would have taken an unknown number for an auto equip goal: `fc_xsEquip` passes anything it
  does not know on to `XsEquipGoal`. This matters for a player whose Engine Tweaks add-on is
  older than the main mod.
- The status line has room for about 36 letters before the money in the bottom bar. The two
  lines the panel writes are held under that by a test.

**Seen in game (Steam copy 1.5.6, 2026-12-25).** Without Engine Tweaks: the button in the
header with its hover text; the panel with eight ticks, icons and names; three columns ticked
off one after the other, the list following each time and the names getting the room; the
buttons ticked off (header buttons, outfit pickers and "Set all 3" gone, the panel staying);
F11 shutting and opening the panel; `columns:` and `buttons:` lines in the log;
`inventory_columns.xml` holding `columns="113" buttons="0"`; the chest screen opening with a
chosen column. Then the game closed and started again, this time with Engine Tweaks' screens
and the add-on built from this code: `settings: columns charisma stab slash blunt, buttons off`
in the log and the inventory opening that way; F11 with the buttons hidden; everything ticked
back on; the button shutting the panel. No error line in `kcd.log` in either run.

**A trap, found in the author's own play (2026-12-25, evening).** With all eight ticks off,
F11 did nothing once the inventory had been shut and opened again: no panel, no way back
short of typing `xs_columns all` in the console. Cause: the panel's labels (and the outfit
pickers, and the status line) are made with the list's font, and `XsRow` in
`ItemView.members.as` noted that font only from a row with a column of ours in it. With no
column chosen no row has one. The panel made earlier in that play did not help: it was gone
when the inventory was opened again. Fix: `XsRow` notes the font, and makes the bottom bar,
from every wide row before it looks at the choice. So with no column and the buttons on, the
outfit pickers and "Set all 3" now show too (in 0.13.0 they did not, when the game started
with `xs_columns none`). Two tests in `tests/planner/panel.test.mjs` fail without it. The
tests had missed it because their helper noted the font by hand.

**Seen in the author's play, same evening (he started the game; Engine Tweaks' screens, the
add-on, and Engine Tweaks' KCSE plugin running).** Every column ticked off one by one and the
buttons off and on; "Set all 3" three times; a chest; a trader for two minutes (`open trader`,
`closed trader`); no error line in `kcd.log`. Then, with the panel open, F10 and a click on a
row at once: the status line said "Busy. Try again after auto equip.", the tick stayed, and
the run ended "All three outfits set".

**The fix seen in game (2026-12-26, a start of my own without the loader, Engine Tweaks'
screens and the add-on).** The kept file said no column and no button; the log's first line
was `settings: columns none, buttons off`. F11 opened the panel with eight empty boxes, on
the first opening of the inventory and again after closing and opening it. A tick on Charisma
and on the buttons brought the column, the outfit pickers and "Set all 3" at once. The chest
showed its one column and the three-bar button. No error line.

**Released 2026-12-26**, the build from `3572445`: Steam Workshop (files, description, change
note) and Nexus (main file, the Engine Tweaks file, page text), both 0.14.0.

**Not seen.** The trader screen by the one who wrote the code (the log only). The Game Pass
copy: where `%USER%` is there, and whether the file is written, is not tried. A controller:
the panel is mouse only (F11 opens it, a click ticks).

## Only stolen things, or none (build 0.15.0, 2026-12-31)

Asked for by a player who scrolled the whole list looking for the hand mark. The red hand button
(`xsStolen`, between the category button and A-Z) steps through three settings, kept in
`ItemView.XS_STOLEN`: 0 everything, 1 only stolen things (lit), 2 no stolen things (lit, with a bar
across the hand). The third was asked for on 2027-01-01, to not sell stolen things by mistake. The
hover text names the setting and what a click does.

- A row's `Stolen` is the frame of the hand drawn on it: 0 none, 1 and 2 the two hands in
  `Apse/item.dds` (red and white). Both count as stolen.
- `ItemView.XsHides(item)` is asked in two places of the game's `InventoryData`, in both builds:
  `m_FilterFunc` (the rows) and `m_UpdateHeadingFunc` (else a category with nothing stolen would
  keep its heading). Changing it takes `UpdateHeading()` and then a filter refresh, in that order.
- "Only stolen" goes to the "All" tab, so nothing stolen is missed; the horse tab stays. A tab
  picked after that narrows it. The other two settings leave the tab alone.
- Auto equip turns it off first: it focuses rows, and a row the list leaves out loses the focus.
- Hiding the mod's buttons turns it off, since the way back would be hidden too. It is not kept
  between openings on purpose: a short list with no reason on screen looks like lost items.
- **Where it is** (2027-01-01, asked for by the same player): the inventory, both lists of a
  trader, and both sides of the chest and loot screen. Each list of a trader has its own switch,
  since each is a movie of its own. The chest screen is one movie, so one switch does both sides.
  The game's other item pickers (repair, washing, minigames) are screens the mod does not touch.
- At a trader, what is picked to sell or buy always shows, on both lists (`XsHides`), stolen or
  not. The status line is on the player's own inventory only; elsewhere the button is the sign.
- The chest screen starts with it off each time it opens (`XsOpened`, called by `fc_open`).
- Both screens draw the button with `ItemView.XsDrawHand` and `XsLightHand`.
- "Transfer all items" moves only what shows: next section.
- Seen in game 1.5.6 on 2027-01-01, with Engine Tweaks: the button in a chest, both sides, on and
  off, with the headings off, and off again when the chest is opened anew. Not seen: a trader.

## "Transfer all items" moves what shows (build 0.15.0, 2027-01-01)

Asked for by a player who held E with the stolen filter on and got the whole chest. The game's
own "Transfer all items" is native code: it moves a whole side and asks the screen nothing. Tried
and seen in game 1.5.6, with Engine Tweaks:

- **Moving many rows at once.** The game moves what it was last told is picked. `onFocusChanged`
  with the ids of many rows, joined with `|`, then `onDoubleClicked`, makes it take them for one
  pile, whatever they are (452 ids in one go). It answers a frame later with its amount box
  ("164 / 164"). `onAmountDialogConfirmClicked` confirms it, the game reads
  `fc_getAmountDialogValue` and moves all. `all.as` answers the box without drawing it. A single
  thing is moved without a box, so a move with no question ends by itself after a second.
- **The double click uses the last `onFocusChanged`; a tap of E asks `fc_getFocusedItem`.** So
  after a move the picked row is told again, or a double click would act on the whole lot.
- **Keeping the held key from the game.** Key actions reach the script through `player.OnAction`
  (press, hold, release). `ActionMapManager.EnableActionMap(name, false)` silences the screen's key
  set (`item_transfer_first` for the player's side, `item_transfer_second` for the other) and says
  "release" for its keys at once. Off and straight on again is not enough: with the key still
  down the game says "hold" and moves everything. So the set stays off until the key is up, which
  is heard through the borrowed set `modal_dialog_info`. That is why the move happens on letting go.
- **Do not move while the key is down.** The game's amount box switches sets too, and a set that
  goes off says "release": ours would take that for the key and give it back while it is held.
- The screen is asked at each press (`fc_xsAskAll`) whether a tab or the hand leaves something
  out. If not, nothing is touched and the game's own "Transfer all items" runs.
- **Clothes in an outfit stay** when moving from the player's side. The game asks about those;
  answering "No" there does the same as this.
- The script's handler goes on when a chest opens and off when it closes, and always passes the
  key on to the handler that was there.
- To try script lines in the running game: a config file with a command that runs its line as Lua
  works, but the console splits a line at `;` and takes one with `=` for a setting.

**Released 2027-01-02**, the build from `a6425aa`, with the stolen filter and the wash line:
Steam Workshop (files, description, change note) and Nexus (main file, the Engine Tweaks file,
changelog, page text), all 0.15.0. Seen in the game before it went out: the filter in the
inventory and a chest, and the move in a chest. **Not seen:** the hand button at a trader, the
wash line, looting a body, a controller, and the game without Engine Tweaks.

## An add-on that sits on top of Engine Tweaks (2026-12-24)

Engine Tweaks (Nexus mod 3975, by tkhquang, 0.1.0) makes the big lists faster. It does it by
replacing the same two screen files this mod replaces, `Libs/UI/ApseInventoryList.gfx` and
`Libs/UI/ItemTransfer.gfx`, so a player gets one mod's screens or the other's. A player asked
for both. `python -I build.py --engine-tweaks` makes those two screens on top of Engine
Tweaks' files in place of the game's (its speed changes stay, our columns and auto equip go
in) and packs them as a second small mod, `inventory_columns_et`, installed beside both.

**Why an add-on and not a second full mod.** With both mods on, the game uses the screen file
of the mod it opened last. Its log says how it orders them: the Steam Workshop mods first,
then the `Mods` folder "in alphabetical order" (a `Mods/mod_order.txt` overrides that; the log
says `not found` when there is none). Engine Tweaks can only be in the `Mods` folder, so:

- our mod from the Workshop is opened before it and loses. Seen with the released 0.13.0: the
  plain lists, no columns, no buttons, and nothing in the log says so (the script still
  loads; there is only no `open inventory` line, because that comes from our screen);
- a second full build installed in our mod's place would lose the same way;
- a mod named to sort after `engine_tweaks` and `inventory_columns` is opened last and wins,
  wherever the main mod came from. That is the add-on (`ET_MOD_ID`, `ET_BEATS` in `build.py`).

The add-on holds only the two screens. The script, the screen definitions, the character
screen and the text come from the main mod, so nothing is in the game twice. It carries the
main mod's version and must match it: its screens call that version's script.

**Released with the author's yes.** Engine Tweaks' page asks that nobody modify its files
without permission (the source is MIT: `tkhquang/KCD2Tools` on GitHub, folder
`EngineTweaks`). The author was asked by private message on Nexus on 2026-12-24 and said yes
the same day, on one condition: a clickable link to Engine Tweaks. The link is in the
description's Compatibility and Credits sections and in the add-on's readme; keep it there.
The add-on is an optional file on the Nexus page only (Engine Tweaks is not on the Workshop),
and is posted again with every new version of the main file.

**What Engine Tweaks changes in the scripts** (its two files exported with FFDec and compared
with the game's, gfx from commit `2dde71f`):

| Script | Its change | Ours in the same script |
|---|---|---|
| `InventoryData.as` | fills the list without a function call per item, redraws one changed row, works out headings late | the sort by a column, which sorts are offered. Other functions: no clash |
| `InventoryItem.as` | remembers translated names, category ids and equip order | our key is taken before the name is translated and `XsApply` runs after: three lines, placed around its block |
| `Dictionary.as`, `TreeData.as` | faster lists | none: we do not touch them |
| `ItemTransfer` main script | money updated once after many moves | our column header: no clash |

`ItemView.as`, the inventory's main script and the character screen are not changed by Engine
Tweaks, so the build uses the same `src/` files as the main one for those.

**How it is laid out.** Like the main build, one level down:

- `vanilla/et/ui/` holds Engine Tweaks' two `.gfx`, `vanilla/et/as/<Screen>/scripts/` their
  FFDec export. Not in the repository, like the rest of `vanilla/`.
- `src/et/shared/scripts/__Packages/InventoryData.as`, `InventoryItem.as` and
  `src/et/transfer/scripts/frame_1/DoAction.as` are Engine Tweaks' scripts with our lines in
  them. They are rebuilt from `patches/et/` by `apply_patches.py`, and `make_patches.py`
  writes those patches (`MAPPING` lists the three). The patches hold our lines only.
- A checkout with no `vanilla/et/` folder skips all of this: `apply_patches.py` says
  `skipped`, `make_patches.py` leaves the three patches as they are, and the main build never
  reads them (`OPTIONAL_BASE` in both tools).
- Each file under `src/ours/` is built in once per build, so the rule "asked for once" counts
  the main build and this one apart.
- The build puts the `et/` scripts over the main ones for the two screens, imports them into
  Engine Tweaks' files, and checks as always that every script it did not touch still
  decompiles the same, here against Engine Tweaks' export. It builds the two screens only,
  so the check that every `src/ours/` file is asked for is the main build's. Output:
  `build\mod-et\inventory_columns_et\` (a manifest and a pak with the two `.gfx`), and with
  `--dist` the zip `InventoryColumns-<version>-for-EngineTweaks.zip`, whose readme is
  `dist-src/README-EngineTweaks.txt`. The add-on has no script, so it writes no log line of
  its own: `kcd.log` shows it by `inventory_columns_et.pak' is opened`.

**Checked.** The build runs clean: 4 scripts replaced in each of the two screens, all others
unchanged (so Engine Tweaks' `Dictionary.as` and `TreeData.as` are in it as they were), and the
three combined scripts decompile with both mods' functions in them. Our lines in the three
`et/` patches are the same lines as in the main patches.

**Run in the game (2026-12-24, Steam 1.5.6).** Our 0.13.0 from the Workshop, Engine Tweaks
0.1.0 and the add-on in `Mods`. Pak order in the log: ours, `engine_tweaks`,
`inventory_columns_et`. The inventory showed all seven columns with their numbers, the auto
equip buttons and "Set all 3"; a chest showed the charisma column with its numbers; the log
had `open inventory` and `open chest` and no script error. So Engine Tweaks' short paths for
filling the list (`FillFromArray`, `ChangeChild`) do reach our numbers. A later run the same
day, with the add-on as `build.py` makes it: sorting by charisma and by stab reorders the
list, and best charisma (F7) changed 15 pieces, none refused, charisma 10.33 to 30 by the
game's own total, the list redrawn right after.

**With Engine Tweaks' program running (2026-12-25).** The runs above had only its screens
on: its program part (a DLL loaded by KCSE) was not running. In an earlier run KCSE itself
loaded but never looked for plugins (its log stopped after the first line). The reason:
KCSE needs a second download that its page does not mention, "Address Library For KCSE"
(Nexus mod 3381), which puts `kcd_addresslib_steam_release_1_5-15693.bin` in
`<game>\KCSE\addresslib\`. Without it KCSE shows an error box ("Address library not
found") that sits behind the full-screen game, waits there, and loads no plugin; the game
itself runs on. A player who reports that Engine Tweaks "does nothing" may have the same
gap.

With the library in place KCSE's log reads "Registered plugin: KCD2_EngineTweaks", and
Engine Tweaks' own log shows all six fixes available and its hooks armed. In that run the
add-on did what it did before: all seven columns and the buttons in the inventory, the
charisma column with numbers in the chest, best charisma (F7) "15 changed, refused 0",
charisma 10 to 30. No script errors in `kcd.log`. Engine Tweaks' closing summary counted
its inventory fix at work during the auto equip ("clears 5 with 12 refresh(es) deferred")
with 0 failed rebuilds, 0 fallbacks and 0 verify mismatches. So its deferred inventory
refresh does not upset the planner, which reads the game's totals after each change.

**Not checked.**

- The trader screen (no trader near the saves used). It is the same screen file as the
  inventory.

**Upkeep.** A new Engine Tweaks version: put its two files and their export in `vanilla/et/`,
run `apply_patches.py`; a patch that no longer fits is redone as in `docs/GAME-UPDATE.md`
section 4. A game update needs Engine Tweaks to update first.

## Hearing about new comments (2026-12-24)

Two comments sat on the Nexus page for up to twelve days before the author saw them. Neither
site tells an author well: Steam shows a new comment only on the site, and Nexus lists it among
its site notifications without the text.

`python -I tools/scripts/comment_watch.py` keeps a list of the comments it has seen and sends
one push per new one through ntfy, with the writer's name and the text.

- **Steam** has a comment feed for the item that anyone may read; the tool reads that.
- **Nexus keeps scripts off its pages on purpose** (a bot check answers 403 to anything that is
  not a person's browser, the forum copy of the thread included), and its public API has no
  mod comments: the `commentThread` and `searchComments` queries of the v2 API are a
  different comment system and know nothing of a mod page's thread. The tool does not try to
  get past the check. Nexus comments are handed in with `--nexus-json`, a file written by
  whoever read the page in a real browser.
- The list of seen comments and the ntfy topic live outside the repository, in
  `.config/kcd2-mod-watch` in the home folder. The topic is kept like a password: it is never
  printed and never committed.
- The first look at a page only fills the list. A comment joins the list only after its push
  was accepted, so a failed push is sent again next run. The author's own comments get no push.

Its tests (`tests/test_comment_watch.py`) use a made-up feed and never go on the network.

## Traps

- Only import scripts that round-trip cleanly. `InvEnum.as` and `TextExtension.as` decompile to
  different control flow after a no-change import, so nothing is added to them.
- `importScript` replaces existing scripts; it cannot add a new class. New code lives in classes
  that already exist.
- After a game update: re-extract `vanilla/` from the new game files, re-run `gen_stats.py`,
  re-apply the edits in `src/` to the new decompiled scripts, rebuild. A stale screen file breaks
  whatever the update added to that screen.
- A mod's files load only at game start, so every build needs a game restart to test.
- **Never ship the script in `Scripts/Startup`.** Registering a UI element listener that early
  crashes the game at launch (seen 2026-12-05; the log stops where the startup scripts load).
- The game's log is `Content\%user%\logbackups\kcd Build(0) <date>.log` under the install folder
  (`C:\XboxGames\Kingdom Come- Deliverance II`), written when the next run starts. The script's
  lines start with `[InventoryColumns]`.
  On the Steam copy the running session's log is `kcd.log` in the game's folder, and the
  older ones are in `logbackups` beside it.
- Flash key events never reach the list, even with `keyevents="1"` on the element. Keys go through
  the script's `bind` instead. Unbound text passed to the tooltip event shows with an `@` before
  each word, so tooltips must be localisation keys.
- FFDec compiles `x = undefined;` on a local as a bare `x;` (the assignment is lost), and
  `!(a >= b)` behaves as `a < b`, which is false when `a` is undefined. Use sentinels and helpers.
- Flash has no "less or equal" instruction. `a <= b` is compiled as "not (a > b)" and `a >= b` as
  "not (a < b)" (seen in the P-code export, 2026-12-06), so both are **true** when either side is
  undefined. JavaScript says false. The Node tests run our code as JavaScript, so they cannot see
  a bug that hangs on this; their inventories give every piece all its numbers.
- The build's "untouched scripts" check ignores `var Name;` member lines; see `same_code`.
- Tested in game on 2026-12-05 (build 0.3): the player inventory, all tabs, sorting both ways, icon headers and tooltips.
  The trader screen and the chest screen were seen on 2026-12-24 (build 0.12.0, see "Seen in
  the game" above). Not yet seen in game: looting a body.
- Belts and pouches (`QuickSlotContainer` rows) are not in the stats table, so their row is blank.
