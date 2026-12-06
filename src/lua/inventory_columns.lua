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
    System.LogAlways("[InventoryColumns] loaded")
end

InventoryColumns:Init()
