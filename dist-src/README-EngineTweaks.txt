INVENTORY COLUMNS FOR ENGINE TWEAKS  (add-on)
For Kingdom Come: Deliverance II, game version 1.5.6.
By FromTheGods. Code written with Claude (Anthropic's AI assistant).
Built on the two item list files of Engine Tweaks by tkhquang, with permission:
https://www.nexusmods.com/kingdomcomedeliverance2/mods/3975

WHAT IT IS FOR
  Inventory Columns and Engine Tweaks both replace the game's two item list screens.
  With both installed the game shows only one mod's screens, so you lose either the
  columns or the faster lists. This add-on holds those two screens with both mods'
  changes in them.

YOU NEED
  - Inventory Columns, the same version as this add-on (the number is in the zip's name).
    From the Steam Workshop or from Nexus, either works.
  - Engine Tweaks, with what it needs.

INSTALL
  1. Open the game's folder, then its Mods folder.
     (In Steam: right-click the game, Manage, Browse local files.)
  2. Copy the inventory_columns_et folder from this zip into Mods.
  3. Do not rename the folder. The game uses the mod it loads last, and the name is
     what puts this one after the other two.

UPDATE
  When Inventory Columns updates, get the add-on of the same version and replace the
  inventory_columns_et folder. An old add-on with a new Inventory Columns can show
  wrong or empty columns.

REMOVE
  Delete the inventory_columns_et folder. Both mods stay as they were.

TESTED
  With Engine Tweaks 0.1.0 on Steam: the columns, sorting by them, the chest screen and
  auto equip, with Engine Tweaks' list screens and its KCSE plugin running. The settings
  panel (F11) with Engine Tweaks' list screens.
  Not tested: the trader screen. If something is off, please report it on the Inventory
  Columns page.

IF THE COLUMNS DO NOT SHOW
  Look in kcd.log in the game's folder for the lines that say a pak "is opened".
  inventory_columns_et.pak has to come after engine_tweaks.pak. If you use a
  mod_order.txt, put inventory_columns_et after engine_tweaks and inventory_columns.
