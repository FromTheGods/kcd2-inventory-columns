-- Inventory Columns: the script side of the mod.
--   1. Tells the inventory screen the player's strength and agility, so auto equip can skip gear
--      the player is too weak or too clumsy for. The screen raises OnXsEvent("player:<screen>")
--      each time it becomes active; this answers with XsSetPlayer.
--   2. Registers console commands for the auto equip goals and binds keys to them. The commands
--      only do something while the inventory is open (the screen ignores them otherwise).
--   3. Writes the mod's lines to the game's log (kcd.log), each with the clock time: what auto
--      equip planned and did, which of the mod's screens is open, and any error of its own that
--      it caught. After a crash those lines say what the mod was doing, and when.
--      tools/scripts/crash_report.py reads them.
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
        UIAction.CallFunction(elementName, instanceId, "XsSetPlayer", stat({ "strength", "str" }), stat({ "agility", "agi" }))
    elseif string.sub(msg, 1, 5) == "idle:" then
        note(string.sub(msg, 6), instanceId, false)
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

-- The chest and loot screen says by itself when it opens and closes. The mod changes that screen
-- (one extra column), so the log should show when it is up.
function InventoryColumns:OnXsTransferEvent(elementName, instanceId, eventName, args)
    guard("OnXsTransferEvent", function()
        if eventName == "OnOpened" then
            note("chest", instanceId, true)
        elseif eventName == "OnClosed" then
            note("chest", instanceId, false)
        end
    end)
end

function InventoryColumns.Equip(goal)
    guard("Equip", function()
        UIAction.CallFunction("ApseInventoryList", -1, "XsEquip", goal)
    end)
end

-- goal number (9 = set up all three outfits), command name, key
local COMMANDS = {
    { 0, "xs_equip_protection", "f6" },
    { 1, "xs_equip_charisma", "f7" },
    { 2, "xs_equip_stealth", "f8" },
    { 3, "xs_equip_balanced", "f9" },
    { 9, "xs_equip_all_outfits", "f10" },
}

function InventoryColumns:Init()
    UIAction.RegisterElementListener(self, "ApseInventoryList", -1, "OnXsEvent", "OnXsEvent")
    for _, eventName in ipairs({ "OnOpened", "OnClosed" }) do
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
            System.AddCCommand(c[2], "InventoryColumns.Equip(" .. c[1] .. ")", "Inventory Columns: auto equip")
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
end

InventoryColumns:Init()
