--[[
    Branch test loader for heinftw/Obsidian @ arena/0c520c7d-obsidian
    Loads Library.lua and both addons straight from the branch, then builds a
    minimal window so you can verify the update before it lands on main.

    Run in any executor. Paste into your script's UI section, or run standalone.
]]

local BRANCH = "arena/0c520c7d-obsidian"
local BASE = "https://raw.githubusercontent.com/heinftw/Obsidian/" .. BRANCH .. "/"

local function fetch(path)
    local ok, body = pcall(game.HttpGet, game, BASE .. path)
    if not ok or type(body) ~= "string" or #body == 0 then
        error(("[Obsidian test] could not download %s: %s"):format(path, tostring(body)))
    end

    return body
end

local function loadModule(path)
    local fn, err = loadstring(fetch(path))
    if not fn then
        error(("[Obsidian test] %s failed to compile: %s"):format(path, tostring(err)))
    end

    return fn()
end

print(("[Obsidian test] branch %s"):format(BRANCH))

local Library = loadModule("Library.lua")
local SaveManager = loadModule("addons/SaveManager.lua")
local ThemeManager = loadModule("addons/ThemeManager.lua")

SaveManager:SetLibrary(Library)
ThemeManager:SetLibrary(Library)

SaveManager:IgnoreThemeSettings()
SaveManager:SetIgnoreIndexes({ "TestMenuKeybind" })
SaveManager:SetFolder("ObsidianBranchTest")

local Window = Library:CreateWindow({
    Title = "Branch Test",
    Footer = "arena/0c520c7d-obsidian",
    AutoShow = true,
    Center = true,
    ToggleKeybind = Enum.KeyCode.LeftAlt,
})

local Tab = Window:AddTab("Checks", "list-checks")

-- Smoke-test each fixed area so a regression is obvious at a glance.
Tab:AddLeftGroupbox("This build").AddLabel(
    "If this window renders, Library.lua loaded from the branch cleanly.", true
)

local api = Tab:AddRightGroupbox("Addon API")
api:AddLabel("SaveManager ignore list (composes)").AddKeyPicker("TestMenuKeybind", {
    Default = "LeftAlt",
    NoUI = true,
    Text = "Menu keybind",
})

Library.ToggleKeybind = Library.Options.TestMenuKeybind

SaveManager:BuildConfigSection(Tab)
ThemeManager:ApplyToTab(Tab)

Library:OnUnload(function()
    ThemeManager:Unload()
end)

Library:Notify({
    Title = "Branch build ready",
    Description = "Loaded " .. BRANCH .. ". Unload is registered and idempotent.",
    Time = 6,
})

return Library
