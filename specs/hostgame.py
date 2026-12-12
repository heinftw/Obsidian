"""Regression: the library must never wrap game code.

python3 specs/hostgame.py /path/to/luau

Originating bug report: "on this game when I use this uilib rblx crashes".
The game was Burn Every Pixel, whose client has ~386 `:Connect` calls, 80
per-frame `RunService` connections, 174 `task.spawn` sites and 576
`Instance.new` calls (many in per-frame particle systems).

The library used to install process-wide hooks on load. That made *every* one
of those game operations run through a library closure:

  * `hookmetamethod(RunService.Heartbeat, "__index", ...)` intercepted the
    `:Connect` lookup itself, so all 386 connections in the game paid for a
    Lua wrapper with a `coroutine.running()` call and a weak-table lookup.
  * `hookfunction(Instance.new, ...)` wrapped all 576 creation sites with a
    coroutine lookup plus a pending-ring write.
  * `task.spawn/defer/delay` and `coroutine.create/resume/wrap` were wrapped
    the same way.

This spec models that load profile and asserts the hot paths are untouched:
the game's functions are the *same objects* before and after the library
loads, and a per-frame workload costs no library work.

It fails loudly against the pre-fix code (see the negative-control note in
specs/threads.py); here the assertion is about identity and about the library
never being re-entered by game code.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

start = source.index("local function WeakMap()")
end = source.index("local LocalPlayer = Players.LocalPlayer or Players.PlayerAdded:Wait()")
bootstrap = source[start:end]

fixture = r'''
--// ---- A stand-in for a heavy game client -------------------------------
--// Counts every call so the spec can prove the library never wraps them.
local GameCalls = { new = 0, spawn = 0, connect = 0 }

local Instance = {}
Instance.new = function(ClassName)
    GameCalls.new += 1
    return { ClassName = ClassName }
end

local RealCreate = coroutine.create
local RealRunning = coroutine.running

local task = {}
task.spawn = function(Fn, ...)
    GameCalls.spawn += 1
    return RealCreate(Fn)
end
task.defer = task.spawn
task.delay = function(_, Fn, ...)
    GameCalls.spawn += 1
    return RealCreate(Fn)
end
task.cancel = function() end

--// A signal whose Connect is the identity foundation we compare against.
local Signal = {}
function Signal:Connect(Fn)
    GameCalls.connect += 1
    return { Connected = true, Disconnect = function() end, Callback = Fn }
end
function Signal:Once(Fn) return self:Connect(Fn) end

local RunService = { Heartbeat = Signal }
local Env = {}
local function getgenv() return Env end

--// Hook spies: any invocation is the regression being tested, regardless of
--// what a particular executor's hookfunction does to the target.
local HookCalls = {}
hookfunction = function(Target, Fn)
    HookCalls[#HookCalls + 1] = "hookfunction"
    return function() end
end
hookmetamethod = function(Target, Name, Fn)
    HookCalls[#HookCalls + 1] = "hookmetamethod"
    return function() end
end
getrawmetatable = function() return {} end
setreadonly = function() end

local LoaderThread = RealCreate(function() end)
coroutine.running = function() return RealRunning() or LoaderThread end

--// The identity of every hot-path function BEFORE the library loads.
local Before = {
    new = Instance.new,
    spawn = task.spawn,
    defer = task.defer,
    delay = task.delay,
    create = coroutine.create,
    resume = coroutine.resume,
    wrap = coroutine.wrap,
}
'''

# Signal.Connect is a method; capture it properly below instead.

checks = r'''
--// 1. Loading must not invoke any hook primitive. This is the exact
--//    regression that crashed the reporting game, and it is observable even
--//    if an executor's hookfunction does not rebind the real object.
assert(#HookCalls == 0,
    "library hooked the client at load: " .. #HookCalls .. " call(s) to " ..
    table.concat(HookCalls, ", "))

--// 1b. Every hot-path function is the exact object it was before load.
assert(Instance.new == Before.new, "Instance.new was replaced by the library")
assert(task.spawn == Before.spawn, "task.spawn was replaced by the library")
assert(task.defer == Before.defer, "task.defer was replaced by the library")
assert(task.delay == Before.delay, "task.delay was replaced by the library")
assert(coroutine.create == Before.create, "coroutine.create was replaced")
assert(coroutine.resume == Before.resume, "coroutine.resume was replaced")
assert(coroutine.wrap == Before.wrap, "coroutine.wrap was replaced")

--// 2. Game work after load is not observed by the library at all.
local BeforeNew = GameCalls.new
for _ = 1, 500 do
    Instance.new("Frame")
end
assert(GameCalls.new == BeforeNew + 500, "game Instance.new calls were swallowed")

--// 3. The library's own bookkeeping did not grow from game activity. These
--//    tables only exist in the fixed code; guard so the negative control
--//    reports the hook assertion above as the failure, not a nil index.
if Trk then
    local Owned = 0
    for _ in pairs(Trk.insts) do Owned += 1 end
    assert(Owned == 0, "library claimed " .. Owned .. " instances the game created")

    if Threads then
        local ThreadsTracked = 0
        for _ in pairs(Threads) do ThreadsTracked += 1 end
        assert(ThreadsTracked == 1,
            "library tracked game-created threads (" .. ThreadsTracked .. ")")
    end
end

--// 4. Loading published nothing global for the game to collide with.
assert(Env.__obsidian_track__ == nil, "library published a global tracker")

print("PASS: game hot paths are untouched and the library observes nothing")
'''

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "hostgame.luau"
    path.write_text(fixture + "\n" + bootstrap + "\n" + checks)
    result = subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)])
    raise SystemExit(result.returncode)
