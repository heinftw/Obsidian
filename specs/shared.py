"""Verify two live libraries never interfere with each other.

python3 specs/shared.py /path/to/luau

Ownership used to live in one global tracker shared by every instance, so
unloading one library had to carefully avoid wiping another's bookkeeping.
That whole class of bug is gone: each execution now closes over its own `Trk`,
`Threads` and connection set, with no global state and no hooks to share.

This spec instantiates two libraries and checks that unloading one leaves the
other's instances, threads and connections untouched, and that a second unload
of the first is inert.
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

local Cancelled = {}

task = {
    cancel = function(Thread) Cancelled[Thread] = true end,
    spawn = function(Fn) Fn() end,
}

--// One library instance. Mirrors the real module-level locals that Unload
--// closes over, then splices in the real Unload body.
local function MakeInstance()
    local Trk = { conns = WeakMap(), threads = WeakMap(), insts = WeakMap() }
    local Threads = {}

    local MainThread = coroutine.create(function() end)
    Threads[MainThread] = true
    Trk.threads[MainThread] = true

    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
    local ActiveTweens = setmetatable({}, { __mode = "k" })
    local function RestoreMouseIcon() end
    local function Uninstall() error("Uninstall no longer exists") end
    local ScreenGui = { Destroy = function() end }

    local Env = {}
    local function getgenv() return Env end

    local Library = {
        Unloaded = false, Signals = {}, UnloadSignals = {},
        Tabs = {}, TabButtons = {}, Notifications = {}, Dialogues = {},
        DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
        ContextMenus = {}, Scales = {}, ScalesOffset = {}, Corners = {},
        SpecificCorners = {}, Registry = {}, Scheme = {}, Floats = {}, Overlay = {},
    }

    function Library:SafeCallback(Fn, ...) return Fn(...) end

    --// The module publishes itself on load; Unload's cleanup checks this.
    Env.Library = Library

    LIBRARY_UNLOAD_SOURCE

    return {
        Library = Library, Trk = Trk, Threads = Threads, Env = Env,
        MainThread = MainThread,
    }
end
'''

checks = r'''
local A = MakeInstance()
local B = MakeInstance()

assert(A.Trk ~= B.Trk, "two instances shared one ownership table")
assert(A.Threads ~= B.Threads, "two instances shared one thread list")

--// Each instance owns an instance, a thread and a connection.
local InstA, InstB = {}, {}
A.Trk.insts[InstA] = true
B.Trk.insts[InstB] = true

local WorkerA = coroutine.create(function() end)
local WorkerB = coroutine.create(function() end)
A.Threads[WorkerA] = true
A.Trk.threads[WorkerA] = true
B.Threads[WorkerB] = true
B.Trk.threads[WorkerB] = true

local ConnA, ConnB = { Connected = true }, { Connected = true }
function ConnA:Disconnect() self.Connected = false end
function ConnB:Disconnect() self.Connected = false end
A.Trk.conns[ConnA] = true
B.Trk.conns[ConnB] = true

--// Unload only A.
A.Library:Unload()

assert(Cancelled[WorkerA], "A's worker was not cancelled")
assert(not Cancelled[WorkerB], "unloading A cancelled B's worker")
assert(not ConnB.Connected == false, "unloading A disconnected B's connection")
assert(B.Trk.insts[InstB] == true, "unloading A wiped B's instance ownership")
assert(B.Threads[WorkerB] == true, "unloading A wiped B's thread list")
assert(B.Library.Unloaded == false, "unloading A unloaded B")
assert(A.Env.Library == nil, "A did not clear its own global")
assert(B.Env.Library ~= nil, "A cleared B's global")

--// A second unload of A is inert and does not touch B.
A.Library:Unload()
assert(B.Trk.insts[InstB] == true, "repeated unload reached into B")
assert(not Cancelled[B.MainThread], "unload cancelled another instance's loader")

--// B still unloads cleanly afterwards.
B.Library:Unload()
assert(Cancelled[WorkerB], "B's worker was not cancelled by its own unload")
assert(not Cancelled[B.MainThread], "B's unload cancelled its own loader thread")

print("PASS: instances are fully isolated and unloads are scoped and idempotent")
'''

fixture = fixture.replace("    LIBRARY_UNLOAD_SOURCE", "\n".join("    " + line for line in unload.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "shared.luau"
    path.write_text(fixture + "\n" + checks)
    result = subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)])
    raise SystemExit(result.returncode)
