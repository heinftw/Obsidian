"""Run isolated cleanup regressions: python3 specs/unload.py /path/to/luau.

Executes the real Library:Unload implementation with mocked Roblox resources.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(__file__).resolve().parents[1] / 'Library.lua').read_text()
unload = source[source.index('function Library:Unload()'):source.rindex('\ngetgenv().Library = Library')]
fixture = r'''
local function fixture()
    local Env = {}
    local function getgenv() return Env end
    local MainThread = coroutine.create(function() end)
    local Worker = coroutine.create(function() end)
    local Running = coroutine.running
    local FallbackMainThread = coroutine.create(function() end)
    coroutine.running = function() return Running() or FallbackMainThread end
    local Co = coroutine.running()
    local Trk = { conns = {}, threads = {[MainThread] = true, [Worker] = true}, insts = {} }
    local Threads = { [MainThread] = true, [Worker] = true }
    local Cancelled = {}
    local task = {
        cancel = function(Thread) Cancelled[Thread] = true end,
        spawn = function(Fn) Fn() end,
    }
    --// Counts completed unloads so idempotence is observable now that there is
    --// no hook teardown to count.
    local Uninstalls = 0
    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
    local ActiveTweens = {}
    local function RestoreMouseIcon() end
    local Destroyed, Disconnected = 0, 0
    local ScreenGui = {Destroy = function() Destroyed += 1 end}
    local Conn = {Connected = true, Disconnect = function(self)
        self.Connected = false
        Disconnected += 1
    end}
    Trk.conns[Conn] = true
    local DestroyedTabs, DestroyedTooltips = {}, {}
    local Library = {Unloaded = false, Signals = {Conn}, UnloadSignals = {}}
    for _, Key in {"Registry", "Tabs", "TabButtons", "Scales", "ScalesOffset", "Corners",
        "SpecificCorners", "ContextMenus", "Notifications", "Dialogues", "DraggableElements",
        "KeybindToggles", "DependencyBoxes"} do
        Library[Key] = {}
    end

    --// Library.Tabs is keyed by tab name, and unload must visit every entry.
    Library.Tabs.Main = {Destroy = function(Tab) table.insert(DestroyedTabs, "Main") end}
    Library.Tabs.Settings = {Destroy = function(Tab) table.insert(DestroyedTabs, "Settings") end}
    Tooltips[1] = {Destroy = function(Tooltip) table.insert(DestroyedTooltips, Tooltip) end}
    function Library:SafeCallback(Fn, ...) return Fn(...) end
    local ThemeManager = {Library = Library, Unloaded = false}
    function ThemeManager:Unload()
        self.Unloaded = true
        self.Library = nil
        if Env.ObsidianThemeManager == self then
            Env.ObsidianThemeManager = nil
        end
    end
    Env.ObsidianThemeManager = ThemeManager
    Env.Library = Library
'''
checks = r'''
    return {Library = Library, Env = Env, Threads = Threads, Trk = Trk, Main = MainThread, ThemeManager = ThemeManager,
        DestroyedTabs = DestroyedTabs, DestroyedTooltips = DestroyedTooltips,
        Worker = Worker, Co = Co, Cancelled = Cancelled,
        Counts = function() return Destroyed, Disconnected, Uninstalls end}
end

local F = fixture()
F.Library:Unload()
assert(not F.Cancelled[F.Main], "cleanup cancelled the caller's loader thread")
assert(F.Cancelled[F.Worker], "cleanup did not cancel its worker")
assert(F.Env.Library == nil, "unload left the global library behind")
assert(F.ThemeManager.Unloaded == true, "unload did not release the ThemeManager addon")
assert(F.Env.ObsidianThemeManager == nil, "unload left the ThemeManager global behind")
assert(next(F.Threads) == nil, "unload left the thread list populated")
F.Library:Unload()
local D, C = F.Counts()
assert(D == 1 and C == 1, "unload must be idempotent")
assert(#F.DestroyedTabs == 2, "unload did not destroy every dictionary-keyed tab")
assert(#F.DestroyedTooltips == 1, "unload did not destroy tooltip signal owners")
assert(F.Library.Window == nil, "unload kept the destroyed window handle")
assert(F.Library.Toggle ~= nil, "unload must leave a no-op Toggle stub")

F = fixture()
local Replacement = {}
--// The replacement gets its own ownership tables; the old instance must not
--// reach into them while finishing its cleanup.
local NewOwner = { threads = {}, insts = {}, conns = {} }
local ReplacementThreads = { [F.Worker] = true, [F.Main] = true }
F.Library.UnloadSignals[1] = function()
    F.Env.Library = Replacement
end
F.Library:Unload()
assert(F.Env.Library == Replacement, "old cleanup erased the replacement library")
assert(not F.Cancelled[F.Main], "old cleanup cancelled the replacement loader")
--// Threads are owned per instance now, so the old instance cancels its own
--// worker and can never reach a replacement's.
assert(F.Cancelled[F.Worker], "unload did not cancel its own worker")
assert(F.Threads[F.Worker] == nil, "old cleanup left its own worker recorded")

--// Script pattern: Library:OnUnload(function() Script:unload() end) where the
--// script's own unload destroys the window and calls Library:Unload() again.
F = fixture()
local WindowDestroyed = false
local WindowHandle = {Destroy = function() WindowDestroyed = true end}
F.Library.ScreenGui = WindowHandle
local Script = {on = true, lib = F.Library, windowGui = WindowHandle}

function Script:unload()
    if not self.on then return end
    self.on = false
    local window = self.windowGui or (self.lib and self.lib.ScreenGui)
    if window then pcall(function() window:Destroy() end) end
    if self.lib and not self.lib.Unloaded then pcall(function() self.lib:Unload() end) end
end

table.insert(F.Library.UnloadSignals, function() Script:unload() end)
F.Library:Unload()

assert(WindowDestroyed, "unload callback did not destroy the script's window")
assert(Script.on == false, "script marked itself unloaded twice or not at all")
assert(F.Library.Unloaded, "library did not unload")
assert(F.Env.Library == nil, "global survived the callback-driven unload")
--// Second and third calls (including from inside callbacks) stay quiet.
assert(pcall(F.Library.Unload, F.Library), "re-entrant Unload errored")
assert(pcall(F.Library.Unload, F.Library), "repeat Unload errored")
assert(#F.Library.UnloadSignals == 0, "unload callbacks were not drained")

print("PASS: loader survival, worker cleanup, idempotence, replacement ownership and globals")
print("PASS: script destroy-then-unload callback pattern stays safe")
'''
with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / 'unload.luau'
    script.write_text(fixture + '\n' + unload + '\n' + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else 'luau', str(script)], check=True)
