-- Inventory Columns: the script side of the mod.
--   1. Tells the inventory screen the player's strength and agility, so auto equip can skip gear
--      the player is too weak or too clumsy for. The screen raises OnXsEvent("player:<screen>")
--      each time it becomes active; this answers with XsSetPlayer.
--   2. Registers console commands for the auto equip goals and for the Columns panel, and binds
--      keys to them. The commands only do something while the inventory is open (the screen
--      ignores them otherwise).
--   3. Writes the mod's lines to the game's log (kcd.log), each with the clock time: what auto
--      equip planned and did, which of the mod's screens is open, and any error of its own that
--      it caught. After a crash those lines say what the mod was doing, and when.
--      tools/scripts/crash_report.py reads them.
--   4. Keeps the player's settings: which of the seven columns show and whether the mod's buttons
--      do. The player sets them in the inventory's Columns panel (the screen sends "set:..."), or
--      with the console commands xs_columns and xs_buttons. Every change is written to a small
--      file in the game's own folder for the player (where its saves are), and read back at
--      start, so a choice lasts. Each list asks for the settings when the game fills it
--      ("options").
-- The game loads this file as the mod's init script, after the UI exists.

InventoryColumns = InventoryColumns or {}

-- build.py writes the mod's version in here when it packs the mod
local VERSION = "@VERSION@"

-- The time of day on this computer, "HH:MM:SS", or nil when the game's Lua has no clock to ask.
-- The game's own call gives a table with hour, min and sec (seen in game 1.5.6, 2026-12-24).
-- Its Lua has no os.date (only os.time and os.clock); that is tried second, for a game that has.
local function clock()
    local ok, t = pcall(function() return System.GetLocalOSTime() end)
    if ok and type(t) == "table" and type(t.hour) == "number" and type(t.min) == "number"
        and type(t.sec) == "number" then
        return string.format("%02d:%02d:%02d", t.hour, t.min, t.sec)
    end
    local ok2, text = pcall(function() return os.date("%H:%M:%S") end)
    if ok2 and type(text) == "string" and #text == 8 then
        return text
    end
    return nil
end

local function log(text)
    local at = clock()
    System.LogAlways("[InventoryColumns] " .. (at and (at .. " ") or "") .. tostring(text))
end

-- Runs one of the mod's own functions. An error in it is written to the log and goes no further:
-- the game never sees it. Returns whether it ran clean.
local function guard(what, f, ...)
    local ok, err = pcall(f, ...)
    if not ok then
        pcall(log, "ERROR in " .. what .. ": " .. tostring(err))
    end
    return ok
end

-- Which of the mod's screens are open, so a line is written only when that changes.
-- A screen can be made of more than one list (a trader has the player's and the trader's), and
-- only one of them is active at a time: the screen is open while any of its lists is, so each
-- name holds the ids of its active lists.
local open = {}

local function note(name, id, isOpen)
    local ids = open[name]
    id = tostring(id)
    if isOpen then
        if not ids then
            ids = {}
            open[name] = ids
            log("open " .. name)
        end
        ids[id] = true
    elseif ids and ids[id] then
        ids[id] = nil
        if next(ids) == nil then
            open[name] = nil
            log("closed " .. name)
        end
    end
end

-- The settings. Column i of the list is bit i of the number the screens are sent.
local COLUMNS = { "charisma", "conspicuousness", "visibility", "noise", "stab", "slash", "blunt" }
local ALL_COLUMNS = 127
local SETTINGS_FILE = "inventory_columns.cfg"
local settings = { columns = ALL_COLUMNS, buttons = 1 }

-- Where the settings are kept between runs of the game. The game's scripts cannot write a file
-- of their own, but the game has one call that writes a table as a small XML file and one that
-- reads it back; both want a second file that says what the table holds. That one is in the
-- mod's pak (build.py writes it there). %USER% is the game's folder for the player, the one with
-- the saves: Saved Games\kingdomcome2 on Windows. (Seen in game 1.5.6, 2026-12-25: the file is
-- written at once, a file that is not there reads as nil, and neither writes a line to the log.)
local STORE_SHAPE = "Scripts/mods/inventory_columns_settings.xml"
local STORE_FILE = "%USER%/inventory_columns.xml"
local storeFailed = false

-- Reads the kept settings. Returns whether there were any: false for no file, for a game
-- without the call, and for a file that holds something else than the mod wrote.
local function loadStore()
    local ok, kept = pcall(function() return CryAction.LoadXML(STORE_SHAPE, STORE_FILE) end)
    if not ok or type(kept) ~= "table" then
        return false
    end
    local columns, buttons = kept.columns, kept.buttons
    if type(columns) ~= "number" or columns < 0 or columns > ALL_COLUMNS or columns ~= math.floor(columns)
        or (buttons ~= 0 and buttons ~= 1) then
        log("settings: the kept settings cannot be used (columns " .. tostring(columns) .. ", buttons "
            .. tostring(buttons) .. "). Starting with everything showing.")
        return false
    end
    settings.columns = columns
    settings.buttons = buttons
    return true
end

-- Writes the settings where loadStore finds them. A game that will not write them is said once:
-- the settings then last until the game closes, as they did before build 0.14.0.
local function saveStore()
    local ok, done = pcall(function()
        return CryAction.SaveXML(STORE_SHAPE, STORE_FILE, { columns = settings.columns, buttons = settings.buttons })
    end)
    if ok and done ~= false then
        storeFailed = false
    elseif not storeFailed then
        storeFailed = true
        log("settings: the game did not keep them (" .. tostring(ok and "it said no" or done)
            .. "). They last until the game closes.")
    end
end

local function columnNames(mask)
    if mask == ALL_COLUMNS then
        return "all"
    end
    local out = {}
    for i, name in ipairs(COLUMNS) do
        if math.floor(mask / 2 ^ (i - 1)) % 2 == 1 then
            out[#out + 1] = name
        end
    end
    return #out > 0 and table.concat(out, " ") or "none"
end

-- Tells one screen the settings. A screen that is not up, or a game file of another mod in its
-- place that has no such function, is not an error worth a line: the settings go out again the
-- next time the screen opens.
local function sendSettings(elementName, instanceId)
    pcall(function()
        UIAction.CallFunction(elementName, instanceId, "XsSetOptions", settings.columns, settings.buttons)
    end)
end

local function sendSettingsToAll()
    sendSettings("ApseInventoryList", -1)
    sendSettings("ItemTransfer", -1)
end

-- "xs_columns charisma noise", "xs_columns all", "xs_columns none". With nothing after it, says
-- what is set. A word it does not know changes nothing.
local function setColumns(text)
    text = string.lower(tostring(text or ""))
    local mask, words = 0, 0
    for word in string.gmatch(text, "[%a_]+") do
        words = words + 1
        if word == "all" then
            mask = ALL_COLUMNS
        elseif word ~= "none" then
            local bit = nil
            for i, name in ipairs(COLUMNS) do
                if name == word then
                    bit = 2 ^ (i - 1)
                end
            end
            if not bit then
                log("columns: \"" .. word .. "\" is not one of: all none " .. table.concat(COLUMNS, " ") .. ". Nothing changed.")
                return
            end
            if math.floor(mask / bit) % 2 == 0 then
                mask = mask + bit
            end
        end
    end
    if words > 0 then
        local changed = settings.columns ~= mask
        settings.columns = mask
        if changed then
            saveStore()
        end
        sendSettingsToAll()
    end
    log("columns: " .. columnNames(settings.columns))
end

-- "xs_buttons on" or "xs_buttons off": the auto equip buttons and outfit pickers in the inventory.
-- The keys work either way.
local function setButtons(text)
    text = string.lower(tostring(text or ""))
    local word = string.match(text, "[%w_]+")
    local before = settings.buttons
    if word == "on" or word == "1" then
        settings.buttons = 1
    elseif word == "off" or word == "0" then
        settings.buttons = 0
    elseif word then
        log("buttons: \"" .. word .. "\" is not on or off. Nothing changed.")
        return
    end
    if word then
        if settings.buttons ~= before then
            saveStore()
        end
        sendSettingsToAll()
    end
    log("buttons: " .. (settings.buttons == 1 and "on" or "off"))
end

-- The Columns panel in the inventory: the screen sends "set:<columns>:<buttons>" for every tick,
-- the columns as the number the screens are sent (bit i for column i), the buttons as 1 or 0.
-- Anything else changes nothing.
local function setFromPanel(msg)
    local columns, buttons = string.match(msg, "^set:(%d+):([01])$")
    columns, buttons = tonumber(columns), tonumber(buttons)
    if not columns or columns > ALL_COLUMNS then
        log("settings: the screen sent \"" .. msg .. "\". Nothing changed.")
        return
    end
    if columns == settings.columns and buttons == settings.buttons then
        return
    end
    if columns ~= settings.columns then
        settings.columns = columns
        log("columns: " .. columnNames(columns))
    end
    if buttons ~= settings.buttons then
        settings.buttons = buttons
        log("buttons: " .. (buttons == 1 and "on" or "off"))
    end
    saveStore()
    -- the list that sent it shows the choice already and takes this as nothing new; any other
    -- screen that is up follows
    sendSettingsToAll()
end

function InventoryColumns.SetColumns(text)
    guard("SetColumns", setColumns, text)
end

function InventoryColumns.SetButtons(text)
    guard("SetButtons", setButtons, text)
end

local function stat(names)
    for _, name in ipairs(names) do
        local ok, value = pcall(function() return player.soul:GetStatLevel(name) end)
        if ok and type(value) == "number" then
            return math.floor(value)
        end
    end
    return 999 -- unknown: do not hide anything
end

local function onListEvent(elementName, instanceId, args)
    local msg = type(args) == "table" and (args[0] or args[1]) or nil
    if type(msg) ~= "string" then
        return
    end
    if msg == "player" or string.sub(msg, 1, 7) == "player:" then
        -- the list became active; what follows the colon is which screen it is showing
        local name = string.sub(msg, 8)
        note(name ~= "" and name or "inventory", instanceId, true)
        sendSettings(elementName, instanceId)
        UIAction.CallFunction(elementName, instanceId, "XsSetPlayer", stat({ "strength", "str" }), stat({ "agility", "agi" }))
    elseif msg == "options" then
        -- the game is filling this list: every list asks for itself, so the two lists of a
        -- trader screen both have the settings before either is the active one
        sendSettings(elementName, instanceId)
    elseif string.sub(msg, 1, 5) == "idle:" then
        note(string.sub(msg, 6), instanceId, false)
    elseif string.sub(msg, 1, 4) == "set:" then
        setFromPanel(msg)
    elseif msg == "outfitnext" then
        -- the character panel owns the outfit buttons; ask it to press "next outfit"
        log("outfit: asking the character panel for the next one")
        UIAction.CallFunction("ApseCharacter", -1, "XsOutfitNext")
    elseif string.sub(msg, 1, 4) == "log:" then
        -- auto equip writes what it planned and what the game refused, for bug reports
        log(string.sub(msg, 5))
    elseif string.sub(msg, 1, 6) == "stats:" then
        -- The game's own totals. Auto equip holds its result against these: its own sums are a
        -- model, and the game has rules the model does not know (pieces it refuses, the cap of 30
        -- on charisma, bonuses from perks). Sent as whole numbers: charisma in hundredths, the
        -- other three (fractions of one) in ten-thousandths.
        local got = {}
        local out = {}
        for _, name in ipairs({ "charisma", "con", "vib", "noi" }) do
            local ok, v = pcall(function() return player.soul:GetDerivedStat(name) end)
            if ok and type(v) == "number" then
                got[name] = math.floor(v * (name == "charisma" and 100 or 10000) + 0.5)
                out[#out + 1] = name .. "=" .. string.format(name == "charisma" and "%.2f" or "%.4f", v)
            end
        end
        log("game " .. string.sub(msg, 7) .. ": " .. table.concat(out, " "))
        if got.charisma and got.con and got.vib and got.noi then
            local tag = string.sub(msg, 7, 11) == "after" and 2 or 1
            UIAction.CallFunction(elementName, instanceId, "XsSetStats", tag, got.charisma, got.con, got.vib, got.noi)
        end
    end
end

function InventoryColumns:OnXsEvent(elementName, instanceId, eventName, args)
    guard("OnXsEvent", onListEvent, elementName, instanceId, args)
end

-- "Transfer all items" on the chest and loot screen moves what shows, and not what a tab or the
-- red hand leaves out. The game's own moves a whole side and asks nobody, so it must not hear of
-- the key being held. What the game does with these (seen in game 1.5.6, 2027-01-01):
--   * the player's OnAction hears every key action of that screen: "transfer_item_all" says
--     "press" at once, and the game moves everything a quarter of a second later if it is held;
--   * an action map that is switched off says "release" for its keys and then nothing at all.
--     Switched on again with the key still down it says "hold" again, and the game moves all.
-- So: at the press the screen is asked whether it leaves anything out. If so, its action map goes
-- off until the key is up. To hear that, the map of the game's small message box is borrowed: it
-- holds one action, "action", on the same key (the key settings change the two together), and
-- with no such box open the game does nothing with it. The move is made only then, with the
-- game's own map back on: made earlier, the game's amount box would switch maps under a held key.
local TRANSFER_MAPS = { [0] = "item_transfer_first", [1] = "item_transfer_second" }
local LISTEN_MAP = "modal_dialog_info"
local HOLD = 0.25      -- seconds; the game's own holdTriggerDelay for this key
local answer           -- what the screen just said: { side =, hides = }
local held             -- while the key is kept from the game: { side =, at = }

-- The side in view, and whether it leaves something out. Nil for a screen that does not say.
local function askChest()
    answer = nil
    UIAction.CallFunction("ItemTransfer", -1, "XsAskAll")   -- answers before it returns
    return answer and answer.side, answer and answer.hides
end

local function onChestKey(action, activation)
    if held then
        if action == "action" and activation == "press" then
            -- a new press, so the release of the one before was never heard (another window was
            -- in front): count from here, or a tap would pass for a long hold
            held.at = os.clock()
        elseif action == "action" and activation == "release" then
            local key = held
            held = nil
            local side = askChest()
            ActionMapManager.EnableActionMap(LISTEN_MAP, false)
            if side ~= key.side then
                -- the other side was clicked meanwhile: the game has put that side's map on itself
                return
            end
            ActionMapManager.EnableActionMap(TRANSFER_MAPS[side], true)
            local all = os.clock() - key.at >= HOLD
            if all then
                log("chest: moving what shows")
            end
            UIAction.CallFunction("ItemTransfer", -1, "XsTransfer", all and 1 or 0)
        end
    elseif action == "transfer_item_all" and activation == "press" then
        local side, hides = askChest()
        local map = hides and TRANSFER_MAPS[side]
        if map then
            held = { side = side, at = os.clock() }
            ActionMapManager.EnableActionMap(map, false)
            local ok, err = pcall(function() ActionMapManager.EnableActionMap(LISTEN_MAP, true) end)
            if not ok then
                held = nil
                ActionMapManager.EnableActionMap(map, true)
                error(err, 0)
            end
        end
    end
end

local chestKeys        -- while a chest is open: { on =, ours =, before = }

local function unhookKeys()
    if held then
        held = nil
        ActionMapManager.EnableActionMap(LISTEN_MAP, false)
    end
    -- another mod may have put its own in since; then ours stays under it, and does nothing
    if chestKeys and chestKeys.on.OnAction == chestKeys.ours then
        chestKeys.on.OnAction = chestKeys.before
    end
    chestKeys = nil
end

local function hookKeys()
    unhookKeys()
    local before = player.OnAction
    if type(before) ~= "function" then
        return
    end
    local keys = { on = player, before = before }
    keys.ours = function(self, action, activation, ...)
        if chestKeys == keys then
            guard("the chest's keys", onChestKey, action, activation)
        end
        return before(self, action, activation, ...)
    end
    chestKeys = keys
    player.OnAction = keys.ours
end

-- The chest and loot screen says by itself when it opens and closes. The mod changes that screen
-- (one extra column), so the log should show when it is up.
function InventoryColumns:OnXsTransferEvent(elementName, instanceId, eventName, args)
    guard("OnXsTransferEvent", function()
        if eventName == "OnOpened" then
            note("chest", instanceId, true)
            sendSettings(elementName, instanceId)
            hookKeys()
        elseif eventName == "OnClosed" then
            note("chest", instanceId, false)
            unhookKeys()
        elseif eventName == "OnXsEvent" then
            local msg = tostring(args and (args[0] or args[1]) or "")
            local side, hides = string.match(msg, "^side:(%d):(%d)$")
            if side then
                answer = { side = tonumber(side), hides = hides == "1" }
            end
        end
    end)
end

function InventoryColumns.Equip(goal)
    guard("Equip", function()
        UIAction.CallFunction("ApseInventoryList", -1, "XsEquip", goal)
    end)
end

-- Opens the Columns panel in the inventory, or shuts it. A call of its own and not one more
-- number for XsEquip: a list file from before build 0.14.0 (another mod's, or an old add-on)
-- has no XsPanel and does nothing, where it would take an unknown number for a goal.
function InventoryColumns.Panel()
    guard("Panel", function()
        UIAction.CallFunction("ApseInventoryList", -1, "XsPanel")
    end)
end

-- what the key does (a goal number for auto equip, 9 = set up all three outfits; or the Lua to
-- run), command name, key
local COMMANDS = {
    { 0, "xs_equip_protection", "f6" },
    { 1, "xs_equip_charisma", "f7" },
    { 2, "xs_equip_stealth", "f8" },
    { 3, "xs_equip_balanced", "f9" },
    { 9, "xs_equip_all_outfits", "f10" },
    { "InventoryColumns.Panel()", "xs_columns_panel", "f11" },
}

function InventoryColumns:Init()
    UIAction.RegisterElementListener(self, "ApseInventoryList", -1, "OnXsEvent", "OnXsEvent")
    for _, eventName in ipairs({ "OnOpened", "OnClosed", "OnXsEvent" }) do
        local ok, err = pcall(function()
            UIAction.RegisterElementListener(self, "ItemTransfer", -1, eventName, "OnXsTransferEvent")
        end)
        if not ok then
            log("ERROR in Init: no listener for the chest screen's " .. eventName .. ": " .. tostring(err))
        end
    end
    local failed = {}
    for _, c in ipairs(COMMANDS) do
        local ok = pcall(function()
            if type(c[1]) == "number" then
                System.AddCCommand(c[2], "InventoryColumns.Equip(" .. c[1] .. ")", "Inventory Columns: auto equip")
            else
                System.AddCCommand(c[2], c[1], "Inventory Columns: the Columns panel")
            end
        end)
        local ok2 = pcall(function() System.ExecuteCommand("bind " .. c[3] .. " " .. c[2]) end)
        if not (ok and ok2) then
            failed[#failed + 1] = c[3]
        end
    end
    if #failed > 0 then
        log("ERROR in Init: these keys were not set up: " .. table.concat(failed, " "))
    end
    -- For testing only, no key: run best charisma, then act as if the result were worse, so the
    -- "put the old outfit back" path can be seen working. Type it in the console.
    pcall(function()
        System.AddCCommand("xs_test_restore", "InventoryColumns.Equip(101)", "Inventory Columns: test the put-back path")
    end)
    -- For bug reports and for the tests, no key: write every piece auto equip can choose from to
    -- the log, one line each starting "dump ". With the inventory open, type it in the console.
    -- tests/planner/fixture.mjs turns those lines into a test inventory.
    pcall(function()
        System.AddCCommand("xs_dump", "InventoryColumns.Equip(200)", "Inventory Columns: write the gear list to the log")
    end)
    log("loaded " .. VERSION .. (clock() and "" or " (no clock: these lines carry no time)"))
    -- The settings. The game puts what was typed after the command, in quotes, where %line
    -- stands (seen in game 1.5.6, 2026-12-24), so the function gets it as one text.
    local set = pcall(function()
        System.AddCCommand("xs_columns", "InventoryColumns.SetColumns(%line)", "Inventory Columns: which columns show (all, none, or names)")
        System.AddCCommand("xs_buttons", "InventoryColumns.SetButtons(%line)", "Inventory Columns: the auto equip buttons, on or off")
    end)
    if not set then
        log("ERROR in Init: the settings commands were not set up")
    end
    -- The player's own settings, as kept the last time one changed. They do not need the
    -- commands: the panel sets them too. Only with nothing kept yet is the file of build 0.13.0
    -- read: the game runs its lines as console commands (so only when there are such commands),
    -- and those keep what they set, so from then on the kept settings are the ones that count.
    -- No file of either kind is the usual case and writes nothing. (The game's scripts cannot
    -- read a loose file themselves; "exec" can, from the game's folder: seen in game 1.5.6,
    -- 2026-12-24.)
    if not loadStore() and set then
        pcall(function() System.ExecuteCommand("exec " .. SETTINGS_FILE) end)
    end
    if settings.columns ~= ALL_COLUMNS or settings.buttons ~= 1 then
        log("settings: columns " .. columnNames(settings.columns) .. ", buttons " .. (settings.buttons == 1 and "on" or "off"))
    end
end

InventoryColumns:Init()
