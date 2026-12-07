-- Inventory Columns: the script side of the mod.
--   1. Tells the inventory screen the player's strength and agility, so auto equip can skip gear
--      the player is too weak or too clumsy for. The screen raises OnXsEvent("player") each time
--      it opens; this answers with XsSetPlayer.
--   2. Registers console commands for the auto equip goals and binds keys to them. The commands
--      only do something while the inventory is open (the screen ignores them otherwise).
-- The game loads this file as the mod's init script, after the UI exists.

InventoryColumns = InventoryColumns or {}

local function stat(names)
    for _, name in ipairs(names) do
        local ok, value = pcall(function() return player.soul:GetStatLevel(name) end)
        if ok and type(value) == "number" then
            return math.floor(value)
        end
    end
    return 999 -- unknown: do not hide anything
end

function InventoryColumns:OnXsEvent(elementName, instanceId, eventName, args)
    local msg = type(args) == "table" and (args[0] or args[1]) or nil
    if msg == "player" then
        UIAction.CallFunction(elementName, instanceId, "XsSetPlayer", stat({ "strength", "str" }), stat({ "agility", "agi" }))
    elseif msg == "outfitnext" then
        -- the character panel owns the outfit buttons; ask it to press "next outfit"
        UIAction.CallFunction("ApseCharacter", -1, "XsOutfitNext")
    elseif type(msg) == "string" and string.sub(msg, 1, 4) == "log:" then
        -- auto equip writes what it planned and what the game refused, for bug reports
        System.LogAlways("[InventoryColumns] " .. string.sub(msg, 5))
    elseif type(msg) == "string" and string.sub(msg, 1, 6) == "stats:" then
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
        System.LogAlways("[InventoryColumns] game " .. string.sub(msg, 7) .. ": " .. table.concat(out, " "))
        if got.charisma and got.con and got.vib and got.noi then
            local tag = string.sub(msg, 7, 11) == "after" and 2 or 1
            UIAction.CallFunction(elementName, instanceId, "XsSetStats", tag, got.charisma, got.con, got.vib, got.noi)
        end
    end
end

function InventoryColumns.Equip(goal)
    UIAction.CallFunction("ApseInventoryList", -1, "XsEquip", goal)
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
    for _, c in ipairs(COMMANDS) do
        local ok, err = pcall(function()
            System.AddCCommand(c[2], "InventoryColumns.Equip(" .. c[1] .. ")", "Inventory Columns: auto equip")
        end)
        System.LogAlways("[InventoryColumns] command " .. c[2] .. " ok=" .. tostring(ok) .. " " .. tostring(err))
        local ok2, err2 = pcall(function() System.ExecuteCommand("bind " .. c[3] .. " " .. c[2]) end)
        System.LogAlways("[InventoryColumns] bind " .. c[3] .. " ok=" .. tostring(ok2) .. " " .. tostring(err2))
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
    System.LogAlways("[InventoryColumns] loaded")
end

InventoryColumns:Init()
