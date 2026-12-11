"""Verify Unload leaves no live handles on the Library table.

python3 specs/purge.py /path/to/luau

Scripts commonly keep `local Library = loadstring(...)()` alive and call
`Library:Unload()` later, sometimes reload but hold the old reference. Every
method that stays reachable as `Library.SomeMethod` is a closure over the
whole GUI tree (ScreenGui, NotificationArea, Templates, Mouse), so a properly
unloaded instance must expose no functional methods and no live instance
references.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()
unload = source[source.index("function Library:Unload()"):source.rindex("\ngetgenv().Library = Library")]

fixture = r'''
local function fixture()
    local Env = {}
    local function getgenv() return Env end
    local Fallback = coroutine.create(function() end)
    local Running = coroutine.running
    coroutine.running = function() return Running() or Fallback end
    local Trk = { conns = {}, threads = {}, insts = {} }
    local Track = { owners = {}, trackers = { [Trk] = true }, pendingRefs = setmetatable({}, { __mode = "k" }) }
    local task = { cancel = function() end, spawn = function(Fn) Fn() end }
    local function Uninstall() end
    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
    local ActiveTweens = setmetatable({}, { __mode = "k" })
    local function RestoreMouseIcon() end
    local function StopTween() end
    local ScreenGui = { Destroy = function() end }

    --// Every element type the library registers is represented so the purge
    --// has to handle them all.
    local Element = function(kind)
        return { Kind = kind, Destroy = function() end }
    end

    local Library = {
        LocalPlayer = {},
        Unloaded = false,
        Signals = {},
        UnloadSignals = {},
        Registry = {},
        Tabs = { Combat = Element("Tab") },
        TabButtons = {},
        Scales = {}, ScalesOffset = {}, Corners = {}, SpecificCorners = {},
        ContextMenus = {}, Notifications = {}, Dialogues = {},
        DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
        Options = Options, Toggles = Toggles, Buttons = Buttons, Labels = Labels,
        Scheme = { BackgroundColor = "x", Font = "y" },
        Floats = { Element("Float") },
        Overlay = Element("Overlay"),
        Window = Element("Window"),
        WindowContainer = Element("Container"),
        ActiveTab = Element("ActiveTab"),
        ActiveLoading = Element("Loading"),
        ActiveDialog = Element("Dialog"),
        KeybindFrame = Element("KeybindFrame"),
        KeybindContainer = Element("KeybindContainer"),
        LocalPlayerRef = {},
    }

    function Library:SafeCallback(Fn, ...) return Fn(...) end
    function Library:Toggle() end
    function Library:Notify() end
    function Library:CreateWindow() end
    function Library:AddTooltip() end
    function Library:MakeDraggable() end
    function Library:UpdateColorsUsingRegistry() end

    --// Nested public API table, like the real Library.Cursor.
    Library.Cursor = {}
    function Library.Cursor:ResetCursor() error("reached the GUI") end
    function Library.Cursor:ChangeIcon() error("reached the GUI") end

    --// The real Unload is installed here so it closes over this fixture's
    --// locals; at file scope it would be nil-indexed at definition time.
    LIBRARY_UNLOAD_SOURCE

    Env.Library = Library
    return { Library = Library, Env = Env, Trk = Trk, Track = Track, ScreenGui = ScreenGui }
end
'''

checks = r'''
local F = fixture()
local Library = F.Library

--// A live instance exposes its API.
assert(type(Library.CreateWindow) == "function", "fixture: API missing before unload")
assert(Library.Window ~= nil, "fixture: window missing before unload")

Library:Unload()

--// 1. No instance handle may survive, otherwise the whole destroyed GUI tree
--//    stays reachable through it.
for _, Key in { "ScreenGui", "Window", "WindowContainer", "Floats", "Overlay",
                "ActiveTab", "ActiveLoading", "ActiveDialog", "KeybindFrame",
                "KeybindContainer", "LocalPlayer", "LocalPlayerRef" } do
    assert(Library[Key] == nil, "unload left a live instance in Library." .. Key)
end

--// 2. The element registries must be empty, not merely repointed.
for _, Key in { "Tabs", "TabButtons", "Notifications", "Dialogues",
                "DraggableElements", "KeybindToggles", "DependencyBoxes",
                "Options", "Toggles", "Buttons", "Labels", "Signals", "UnloadSignals" } do
    local Count = 0
    for _ in pairs(Library[Key] or {}) do Count += 1 end
    assert(Count == 0, "unload left " .. Count .. " entries in Library." .. Key)
end

--// 3. Methods must be replaced by inert stubs. A surviving real method is a
--//    closure over the destroyed GUI tree.
for _, Name in { "CreateWindow", "AddTooltip", "MakeDraggable", "UpdateColorsUsingRegistry",
                 "Toggle", "Notify", "Unload" } do
    local Fn = Library[Name]
    assert(type(Fn) == "function", "unload removed " .. Name .. " instead of stubbing it")

    --// Stubs must not reach the GUI: calling them after unload must be quiet.
    local Ok = pcall(Fn, Library)
    assert(Ok, "stubbed " .. Name .. " errored after unload")
end

--// 4. Scheme is reset so a theme addon holding the old table cannot keep the
--//    instance alive through it.
assert(type(Library.Scheme) == "table", "Scheme was removed instead of reset")
local SchemeCount = 0
for _ in pairs(Library.Scheme) do SchemeCount += 1 end
assert(SchemeCount == 0, "unload left Scheme entries behind")

--// 5. Nested API tables keep their shape but must not reach the GUI.
assert(type(Library.Cursor) == "table", "unload removed the Cursor API table")
for _, Method in { "ResetCursor", "ChangeIcon" } do
    assert(type(Library.Cursor[Method]) == "function", "Cursor." .. Method .. " was removed")
    assert(pcall(Library.Cursor[Method], Library.Cursor), "Cursor." .. Method .. " reached the GUI after unload")
end

print("PASS: unload purges handles, empties registries, stubs methods and resets scheme")
'''

fixture = fixture.replace("    LIBRARY_UNLOAD_SOURCE", "\n".join("    " + line for line in unload.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "purge.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
