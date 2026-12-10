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
    local Co = coroutine.running()
    local Trk = { conns = {}, threads = {[MainThread] = true, [Worker] = true}, insts = {} }
    local Track = { owners = {[MainThread] = Trk, [Worker] = Trk}, trackers = {[Trk] = true} }
    local Cancelled = {}
    local task = {cancel = function(Thread) Cancelled[Thread] = true end}
    local Uninstalls = 0
    local function Uninstall() Uninstalls += 1 end
    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens = {}, {}
    local Destroyed, Disconnected = 0, 0
    local ScreenGui = {Destroy = function() Destroyed += 1 end}
    local Conn = {Connected = true, Disconnect = function(self)
        self.Connected = false
        Disconnected += 1
    end}
    Trk.conns[Conn] = true
    local Library = {Unloaded = false, Signals = {Conn}, UnloadSignals = {}}
    for _, Key in {"Registry", "Tabs", "TabButtons", "Scales", "ScalesOffset", "Corners",
        "SpecificCorners", "ContextMenus", "Notifications", "Dialogues", "DraggableElements",
        "KeybindToggles", "DependencyBoxes"} do
        Library[Key] = {}
    end
    function Library:SafeCallback(Fn, ...) return Fn(...) end
    Env.Library = Library
'''
checks = r'''
    return {Library = Library, Env = Env, Track = Track, Trk = Trk, Main = MainThread,
        Worker = Worker, Co = Co, Cancelled = Cancelled,
        Counts = function() return Destroyed, Disconnected, Uninstalls end}
end

local F = fixture()
F.Library:Unload()
assert(not F.Cancelled[F.Main], "cleanup cancelled the caller's loader thread")
assert(F.Cancelled[F.Worker], "cleanup did not cancel its worker")
assert(F.Env.Library == nil, "unload left the global library behind")
assert(F.Track.owners[F.Main] == nil, "unload left stale thread ownership")
F.Library:Unload()
local D, C, U = F.Counts()
assert(D == 1 and C == 1 and U == 1, "unload must be idempotent")

F = fixture()
local Replacement = {}
local NewOwner = {threads = {}}
F.Library.UnloadSignals[1] = function()
    F.Env.Library = Replacement
    F.Track.trackers[NewOwner] = true
    F.Track.owners[F.Main] = NewOwner
    F.Track.owners[F.Worker] = NewOwner
end
F.Library:Unload()
assert(F.Env.Library == Replacement, "old cleanup erased the replacement library")
assert(not F.Cancelled[F.Main], "old cleanup cancelled the replacement loader")
assert(not F.Cancelled[F.Worker], "old cleanup cancelled a reassigned worker")
assert(F.Track.owners[F.Main] == NewOwner, "old cleanup erased new ownership")
local _, _, Uninstalls = F.Counts()
assert(Uninstalls == 0, "old cleanup uninstalled the replacement's hooks")
print("PASS: loader survival, worker cleanup, idempotence, replacement ownership and globals")
'''
with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / 'unload.luau'
    script.write_text(fixture + '\n' + unload + '\n' + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else 'luau', str(script)], check=True)
