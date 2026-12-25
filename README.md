# Inventory Columns and Auto Equip

A mod for **Kingdom Come: Deliverance II** (PC, game version 1.5.6).

- Seven sortable columns in the inventory list: charisma, conspicuousness, visibility, noise,
  stab, slash, blunt. The numbers count quality, wear and dirt.
- One-key auto equip: **F6** best protection, **F7** best charisma, **F8** best stealth,
  **F9** balanced, **F10** fills all three outfits.
- One extra column on chest and loot screens.
- A settings panel in the inventory (**F11**): tick which columns show, and hide the buttons to
  use only the keys. The game remembers the choice.

![The inventory after pressing F8: best stealth, 13 pieces changed](publish/images/03-auto-equip-best-stealth.jpg)

## Get the mod

- **Steam:** subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3852185579) and start the game.
- **PC Game Pass, Epic, GOG:** download the zip from [Nexus Mods](https://www.nexusmods.com/kingdomcomedeliverance2/mods/4127) and follow the README inside it.

Use one or the other, not both. Players do not need anything from this repository.

## What is in this repository, and what is not

This is the **source for the parts we wrote**. It holds no game files.

| Here | Not here |
|---|---|
| `build.py`, `tools/scripts/` - the build and the generators | The game's screen files (`.gfx`) and their decompiled scripts |
| `src/ours/` - our own ActionScript: the columns, the auto equip planner and job | The game's data tables, and the item table generated from them |
| `patches/` - where the game's screen scripts and UI definitions call ours, as differences only | JPEXS Free Flash Decompiler (get it from its own project) |
| `src/lua/`, `src/localization/` - the script and text, entirely ours | |
| `tests/` - tests of the tools, and of the auto equip code against a fake game (made-up inventories) | |
| `docs/NOTES.md` - how it works, the measured rules, the traps | |

The mod changes three of the game's Scaleform screens. Those screens belong to Warhorse Studios,
so their code is not published here. Our own functions live in `src/ours/`; the `patches/` files
record only the lines where the game's scripts call them, and the build puts the two together.
To rebuild the mod you need your own copy of the game.

## Build it yourself

You need: the game (version 1.5.6), Python 3, Java, and
[JPEXS Free Flash Decompiler](https://github.com/jindrapetrik/jpexs-decompiler) unpacked into
`tools/ffdec/`.

1. From your own game files, fill a `vanilla/` folder:
   - `vanilla/ui/` - `ApseInventoryList.gfx`, `ItemTransfer.gfx`, `ApseCharacter.gfx`
     (from `Libs/UI/` inside the game's paks).
   - `vanilla/as/<ScreenName>/scripts/` - each screen's scripts, exported with FFDec
     (`-format script:as -export script`).
   - `vanilla/uielements/` - `ApseInventoryList.xml`, `ApseCharacter.xml`
     (from `Libs/UI/UIElements/`).
   - `vanilla/tables/` - the item and body tables listed at the top of
     `tools/scripts/gen_stats.py` (from `Libs/Tables/`).
2. Rebuild the edited sources: `python -I tools/scripts/apply_patches.py vanilla patches src`.
   It checks that your files are the version the patches were made for, and stops if not.
   The patches match the scripts exactly as FFDec **26.6.0** exports them from game version
   **1.5.6**. Another game version or decompiler version is refused, on purpose.
3. Generate the item table:
   `python -I tools/scripts/gen_stats.py vanilla/tables src/generated/XsData.snippet`.
4. Build: `python -I build.py` (add `--dist` for a zip, `--install` to copy it into the
   Game Pass mods folder).

The build puts our code from `src/ours/` into the rebuilt scripts (each has a marker line where a
file goes), imports them into copies of the game's screens with FFDec, then decompiles the result
and checks that every script it did not mean to touch is unchanged.

After a game update the patches will not apply. The screens have to be extracted again and the
changes carried over by hand.

## Contributing

Bug reports and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Every pull
request runs automatic checks (no game files, patches well formed, tests). They cannot build the
mod, so changes are also tried in game before they are merged.

## How it works, in short

- The game gives the inventory list only a name, an icon and a few numbers per row. The extra
  numbers come from a table built from the game's own item data, matched by name key and icon.
- Charisma, conspicuousness and visibility are worked out by **body part**: each part counts only
  the outermost piece on it, weighted by how much the part matters. Noise adds up every piece
  worn. These rules were measured in game, one piece at a time. See `docs/NOTES.md`.
- Armour adds up differently: every layer counts, and a piece counts by how much of each body
  part it covers. Leg plates that also cover the feet count about twice. This fits the readings
  taken so far; it has not been measured for every part. See `docs/NOTES.md`.
- Auto equip scores a whole outfit by those rules and climbs to the best one, then equips it
  through the game's own double-click event.

## How it was made

The code was written with Claude (Anthropic's AI assistant), directed and tested in game by
FromTheGods. The history before the first commit here was not under version control.

## Licence and disclaimer

Our own code and patches are under the MIT licence (see `LICENSE`). That licence covers only what
we wrote. It gives no rights to Kingdom Come: Deliverance II or to any of its files.

This is an unofficial fan mod. It is not made, endorsed or supported by Warhorse Studios,
Deep Silver or PLAION. Kingdom Come: Deliverance II is their trademark and property.
