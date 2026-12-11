"""Verify two live libraries do not destroy each other's tracking data.

python3 specs/shared.py /path/to/luau

The thread tracker is shared through a global so the task/coroutine hooks are
installed only once. Unloading one library must therefore clean up only its own
bookkeeping: clearing the shared maps used to wipe a still-live instance's
thread records, which silently disabled that instance's cleanup later.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()
unload = source[source.index("function Library:Unload()"):source.rindex("\ngetgenv().Library = Library")]

fixture = r'''
local function WeakMap() return setmetatable({}, { __mode = "k" }) end

local Track = {
    installed = true,
    hooks = {},
    owners = WeakMap(),
    pending = {},
    pendingRefs = WeakMap(),
    pn = 0,
    trackers = {},
}

local Cancelled = {}
local Uninstalls = 0
local function Uninstall() Uninstalls += 1 end

task = { cancel = function(T) Cancelled[T] = true end, spawn = function(Fn) Fn() end }

--// Builds one library instance whose Unload closes over its own tracker and
--// registries, while the shared Track is passed in.
local function MakeInstance(Env)
    local Fallback = coroutine.create(function() end)
    local Running = coroutine.running
    coroutine.running = function() return Running() or Fallback end

    local Trk = { conns = WeakMap(), threads = WeakMap(), insts = WeakMap() }
    Track.trackers[Trk] = true

    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
    local ActiveTweens = setmetatable({}, { __mode = "k" })
    local function RestoreMouseIcon() end
    local ScreenGui = { Destroy = function() end }

    local function getgenv() return Env end

    local Library = {
        Unloaded = false, Signals = {}, UnloadSignals = {},
        Tabs = {}, TabButtons = {}, Notifications = {}, Dialogues = {},
        DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
        ContextMenus = {}, Scales = {}, ScalesOffset = {}, Corners = {},
        SpecificCorners = {}, Registry = {}, Scheme = {}, Floats = {}, Overlay = {},
    }

    function Library:SafeCallback(Fn, ...) return Fn(...) end

    LIBRARY_UNLOAD_SOURCE

    return Library, Trk
end
'''

checks = r'''
local EnvA, EnvB = {}, {}
local LibA, TrkA = MakeInstance(EnvA)
local LibB, TrkB = MakeInstance(EnvB)

--// Each instance owns a worker thread and a pending thread reference.
local CoA = coroutine.create(function() end)
local CoB = coroutine.create(function() end)
TrkA.threads[CoA] = true
TrkB.threads[CoB] = true
Track.owners[CoA] = TrkA
Track.owners[CoB] = TrkB
Track.pendingRefs[CoA] = CoA
Track.pendingRefs[CoB] = CoB
Track.pending[1] = { "thread", CoA, CoA }
Track.pending[2] = { "thread", CoB, CoB }

--// Unload only A. B is still live.
LibA:Unload()

assert(Cancelled[CoA], "A's worker was not cancelled")
assert(not Cancelled[CoB], "unloading A cancelled B's worker")

--// B's ownership records must survive A's teardown.
assert(Track.owners[CoB] == TrkB, "unloading A wiped B's thread ownership")
assert(TrkB.threads[CoB], "unloading A wiped B's thread map")
assert(Track.trackers[TrkB] ~= nil, "unloading A dropped B's tracker")

--// The tracker global and hooks must stay because B is still alive.
assert(Uninstalls == 0, "unloading A uninstalled hooks still used by B")
assert(Track.pendingRefs[CoB] == CoB, "unloading A wiped B's pending reference")

--// Now B unloads last: everything goes.
LibB:Unload()
assert(Cancelled[CoB], "B's worker was not cancelled")
assert(Uninstalls == 1, "last unload did not uninstall the shared hooks")

local PendingCount = 0
for _ in pairs(Track.pending) do PendingCount += 1 end
assert(PendingCount == 0, "last unload left " .. PendingCount .. " pending entries")
assert(Track.pn == 0, "last unload left the pending counter at " .. Track.pn)
local RefCount = 0
for _ in pairs(Track.pendingRefs) do RefCount += 1 end
assert(RefCount == 0, "last unload left " .. RefCount .. " pending references")

print("PASS: unloads scope to their own instance and the last one clears the tracker")
'''

fixture = fixture.replace("    LIBRARY_UNLOAD_SOURCE", "\n".join("    " + l for l in unload.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "shared.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
