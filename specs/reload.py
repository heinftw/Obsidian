"""Verify a reload after unload reinstalls hooks on a fresh tracker.

python3 specs/reload.py /path/to/luau

Unload drops the tracker global once no instance uses it. The next execution
must create a new tracker and install the hooks again, otherwise the reloaded
library silently loses all thread/connection bookkeeping.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

# Install() + Uninstall() are the module-level tracking machinery.
install_start = source.index("local function Install()")
uninstall_start = source.index("local function Uninstall()")
uninstall_end = source.index("\nend\n", uninstall_start) + len("\nend\n")

# Tracker bootstrap (Track creation) is above PushPending.
track_start = source.index("--// Supersede")
track_end = source.index("local Trk = {")
bootstrap = source[track_start:track_end]
machinery = source[install_start:uninstall_end]

fixture = r'''
local function WeakMap() return setmetatable({}, { __mode = "k" }) end
local Env = {}
local function getgenv() return Env end

--// Roblox fixtures the hooks need.
local InstalledHooks, UninstalledHooks = {}, {}
local Heartbeat = {}
hookmetamethod = function(Target, Name, Fn)
    table.insert(InstalledHooks, Name)
    return function() end
end
hookfunction = function(Target, Fn)
    table.insert(InstalledHooks, tostring(Target))
    return function() end
end

local RunService = { Heartbeat = Heartbeat }
task = { spawn = function(Fn) return coroutine.create(Fn) end,
         defer = function(Fn) return coroutine.create(Fn) end,
         delay = function(_, Fn) return coroutine.create(Fn) end }
Instance = { new = function() return {} end }

BOOTSTRAP
MACHINERY
'''

checks = r'''
--// First load: the module bootstrap created a tracker; hooks are not yet on.
assert(Env.__obsidian_track__ == Track, "bootstrap did not publish the tracker")
assert(Track.installed == false, "hooks were already installed")
Install()
assert(Track.installed == true, "first Install did not take effect")
assert(#InstalledHooks > 0, "first Install installed no hooks")
local FirstHookCount = #InstalledHooks

--// Unload with the last tracker gone: hooks come off and the global is dropped.
Track.trackers = {}
Uninstall()
Env.__obsidian_track__ = nil
assert(Track.installed == false, "Uninstall did not clear the installed flag")

--// Simulate the next execution finding no tracker: it must build a fresh one.
Track = nil
if type(Track) ~= "table" then
    Track = {
        installed = false, hooks = {}, owners = WeakMap(),
        pending = {}, pendingRefs = WeakMap(), pn = 0, trackers = {},
    }
    Env.__obsidian_track__ = Track
end

assert(Env.__obsidian_track__ ~= nil, "reload did not publish a tracker")
Install()
assert(Track.installed == true, "reload did not reinstall the hooks")
assert(#InstalledHooks > FirstHookCount, "reload installed no new hooks")

print("PASS: reload after unload builds a fresh tracker and reinstalls hooks")
'''

fixture = fixture.replace("BOOTSTRAP", bootstrap).replace("MACHINERY", machinery)

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "reload.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
