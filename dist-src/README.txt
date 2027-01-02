INVENTORY COLUMNS  (version 0.15.0)
A mod for Kingdom Come: Deliverance II, built for game version 1.5.6.
By FromTheGods. Code written with Claude (Anthropic's AI assistant).

NEW IN 0.15.0
  - A new button with a red hand, at the top left of the list. Click once to see only
    stolen things, again to hide stolen things (handy when you sell), and once more to
    see everything. It is in your inventory, in chests, when you loot,
    and at traders (on your side and theirs).
  - In chests and when you loot, "Transfer all items" now moves only what you can see:
    pick a tab, or use the red hand, and the rest stays where it is.
  - Best charisma now tells you when dirt is holding your charisma down, and about how
    much you would have after a wash.

NEW IN 0.14.0
  - No more typing to choose your columns. Click the new three-bar button at the top
    of the list (or press F11) and tick what you want to see.
  - The game now remembers your choice. It stays the same every time you start the
    game. See "SETTINGS" below.

NEW IN 0.13.0
  - You can choose which of the seven columns show. With fewer columns the item
    names get more room.
  - You can hide the mod's buttons and use only the keys (F6 to F10).
  - Both are optional. Change nothing and the mod looks as it did. See "SETTINGS" below.

NEW IN 0.12.0
  - Nothing new to see in the game. This version is about finding the cause of crashes.
  - The mod's lines in kcd.log now carry the time, say which of its screens is open
    (inventory, trader, chest), and say when a run starts. If the mod's own script
    hits an error, it writes a line with ERROR in it instead of failing silently.
  - If your game crashes, please send kcd.log from the game's folder BEFORE you start
    the game again (the next start begins a new one; the old one moves to the
    logbackups folder). See "IF THE GAME CRASHES" below.

NEW IN 0.11.1
  - Best protection and balanced now weigh leg armour with built-in feet against your
    best legs and shoes together. Before, it could cost you good shoes for a small gain.
  - Auto equip is steadier. It stops cleanly if you switch outfit while it runs, it no
    longer undoes a slow click with a second one, and a piece that keeps coming off is
    left out instead of being tried over and over.
  - Best stealth now sees smaller changes when it checks the game's totals. Best
    charisma and best stealth change nothing when no outfit is better than yours.
  - If your old outfit cannot be put back in full, the mod says how many pieces differ.

NEW IN 0.11.0
  - The list is tidier. Every column now has its own dividing line, the columns are
    evenly spaced, and the outfit shields sit in the middle of their own column.
    Before, the game's six old lines cut through the new columns.
  - Best charisma and best stealth now check the game's own numbers before and after.
    If the new outfit is not better, your old one is put back and the mod says so.
    If charisma is already 30, the most the game allows, nothing is changed.
    Before, a high-level character could lose charisma by pressing F7.
  - Auto equip now knows that leg armour with built-in feet takes the place of shoes
    and boots, and carries spurs. When the game takes a piece off to make room for
    another, the mod notices and plans around it instead of leaving you half dressed.
  - Each run writes a few lines starting with [InventoryColumns] to kcd.log (what it
    planned, what the game refused, the totals before and after). Send that file with
    a bug report.

NEW IN 0.10.0
  - The mod now tells the game which version it is built for (1.5.6). After a game
    update the game switches the mod off by itself, instead of the mod putting old
    screens over new ones. Get the new version of the mod when that happens.

NEW IN 0.9
  - The list columns are spaced out again, so big numbers no longer touch the outfit
    shield, the quality mark or each other.

NEW IN 0.8
  - Best charisma and best stealth now work the way the game does: by what shows on
    each part of your body. A fine shirt under a plain coat counts for nothing, so the
    goal now takes off a plain outer piece that hides a better one, and keeps good armour
    on instead of stripping it. In 0.7 the charisma goal could lower your charisma.
  - The outfit shields in the bottom bar no longer sit on top of a long weight number.
  - To update: delete the old inventory_columns folder, then put this one in its place.

WHAT IT DOES
  1. Seven new columns in the inventory list, each with the game's own icon:
     charisma, conspicuousness, visibility, noise, stab, slash, blunt.
     Click a column's icon to sort by it. Click again to flip the order.
     The numbers are what the item is worth right now (wear, dirt and quality counted).
     On clothing, stab/slash/blunt are armour. On weapons they are damage.
  2. Auto equip. Four buttons at the top left of the list (or the keys below):
       F6  best protection
       F7  best charisma
       F8  best stealth (quietest, least visible; takes off mail and plate)
       F9  balanced
     It changes the outfit you have on. It skips gear under 10% condition and gear
     you lack the strength or agility for. For protection and balanced it also picks
     your best weapon; the game then asks which weapon slot to use - press E.
     If dirt is holding your charisma down, best charisma says so when it is done, for
     example "Outfit 2: charisma 25, 30 if washed". That is an estimate.
  3. All three outfits at once. In the bar under the list there are three small
     shields (outfit 1, 2, 3), each with a goal icon beside it. Click one to change
     that outfit's goal. Then click "Set all 3" (or press F10). It fills each outfit
     and goes back to the one you were wearing. This does not touch weapons.
     Your goal picks reset when you close the game (1 protection, 2 charisma, 3 stealth).
  4. Stolen things. Click the red hand at the top left of the list to step through:
       - only stolen things (the hand is lit)
       - no stolen things (a bar across the hand), so you do not sell them by mistake
       - everything again
     Pick a tab to narrow it. On the horse tab it works on what your horse carries.
     The same button is in chests, when you loot, and at traders. At a trader, what you
     have already picked to sell or buy always shows.
     "Transfer all items" in a chest (hold E) then moves only what shows, also on a tab.
     It happens when you let go of the key. From your side, what is in one of your three
     outfits stays with you. With everything showing it works as the game made it.
  5. Chests and looting: one new column. Click its icon to step to the next number.

  The keys only work while the inventory is open. F11 opens the settings panel.

SETTINGS  (optional)
  Out of the box all seven columns and all the buttons show.

  To change that, open the inventory and click the small button with three bars, at
  the top of the list, just left of the new columns. Or press F11. A panel opens:

      [x] Charisma              each tick is one column. Click a line to take the
      [x] Conspicuousness       tick off, and that column goes away. Click again to
      [x] Visibility            bring it back. With fewer columns the item names get
      [x] Noise                 more room.
      [x] Stab defence
      [x] Slash defence
      [x] Blunt defence
      [x] Auto equip buttons    the mod's buttons. Without the tick they are hidden.
                                F6 to F10 still work.

  The list changes at once, and the game remembers your choice: it is the same the
  next time you start the game, in every save. Click the button again, or press F11,
  to close the panel.

  With the buttons hidden, the three-bar button is hidden too. Press F11 to open the
  panel again.

  Keys only, with the list as the game made it: take off all eight ticks.

  On chest and loot screens the one new column steps through the columns you chose.
  A column you hide cannot be sorted by; a list sorted by it goes back to sorting by name.

  The panel needs the mouse. The typed commands from version 0.13.0 (xs_columns,
  xs_buttons, in the ~ console) still work, and are now remembered too. If you made
  an inventory_columns.cfg file for 0.13.0, it is read one last time and you can
  delete it. Your choice is kept in a small file, inventory_columns.xml, in
  Saved Games\kingdomcome2 (where the game keeps its saves). Delete that file to get
  everything back as it was.

INSTALL
  Unzip. You get a folder named  inventory_columns  . Put that folder here:

  Steam, Epic, GOG:
      <the game's folder>\Mods\inventory_columns
      (make the Mods folder if there is none; on Steam: right-click the game,
       Manage, Browse local files)

  PC Game Pass / Xbox app:
      Documents\kingdomcome_mods\inventory_columns
      (make the kingdomcome_mods folder if there is none. Do NOT use the game's folder.)

  Then start the game. That is all.

  Do NOT make a mod_order.txt file for this. With no such file the game loads
  every mod in the folder. If you already have a mod_order.txt in the Mods folder,
  the game loads only the mods listed in it (Steam Workshop mods too): add a line
  that says  inventory_columns  , or delete the file, and restart the game.

REMOVE
  Delete the inventory_columns folder and restart the game. Saves are not touched.

IF THE GAME CRASHES
  It may or may not be this mod. These help find out:
  1. Do not start the game again yet. Copy the file  kcd.log  from the game's folder
     (Steam: right-click the game, Manage, Browse local files). If you already started
     the game again, take the newest file in the  logbackups  folder instead.
  2. If the game showed a "Crash Report" window, click "View Report Details" and
     copy the text, or take a screenshot of it.
  3. Send both with a note of what you were doing (which screen was open).
  The lines the mod wrote start with [InventoryColumns]. They hold no personal data:
  item names, numbers, the time of day.

GOOD TO KNOW
  - Built for game version 1.5.6. After a game update the game switches the mod off
    until a new version of the mod is out. If the inventory ever looks wrong anyway,
    remove the mod.
  - It replaces the game's inventory list, the chest/loot screen and the character
    panel files. It will clash with other mods that change those screens
    (inventory overhauls, inventory sorters that edit the screen, price-per-weight columns).
    Mods that only rename items are fine.
  - Tested on PC Game Pass and Steam with mouse and keyboard. Not tested on Epic or
    GOG, or with a controller.
  - The column numbers come from the plain game's item tables. If another mod changes
    an item's stats or adds new items, the columns can show the old numbers, or
    nothing, for those items. Best charisma and best stealth still check the game's
    real totals.
  - A few numbers can be off by one compared with the item panel.
  - Belts and pouches show no numbers. The top quality tier uses an estimate.
  - Trader screens and the chest/loot column are built but had little testing.
  - The settings were tested on the Steam copy. On PC Game Pass they are not tested
    yet; the game's folder there is  C:\XboxGames\Kingdom Come- Deliverance II\Content  .
