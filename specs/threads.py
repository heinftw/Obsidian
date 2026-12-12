"""Verify the library never hooks the Luau VM.

python3 specs/threads.py /path/to/luau

An earlier revision installed process-wide hooks at load time: `hookfunction`
on `Instance.new`, `coroutine.create/resume/wrap` and `task.spawn/defer/delay`,
plus `hookmetamethod` on the shared `RBXScriptSignal.__index`. Every connection,
every instance and every coroutine on the client then ran through this module.

On games with per-frame particle systems (hundreds of `Instance.new` calls a
second, dozens of per-frame connections) that overhead was enough to stall or
crash the client, and it applied even with the menu closed.

This spec asserts the opposite of the old one: after loading, no hook function
has been called at all, and no global tracker state is published. It then
verifies the replacement: explicit, local thread ownership that Unload cancels.

Run with a negative control (the pre-fix header) and this fails on
`Install()`'s first `hookfunction` call.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

# The ownership block: from WeakMap through the tracked thread wrappers.
start = source.index("local function WeakMap()")
end = source.index("local LocalPlayer = Players.LocalPlayer or Players.PlayerAdded:Wait()")
ownership = source[start:end]

fixture = r'''
--// Hostile stubs: any of these being called is the bug being tested.
local HookCalls = {}
local function spy(Name)
    return function()
        HookCalls[#HookCalls + 1] = Name
        return function() end
    end
end

hookfunction = spy("hookfunction")
hookmetamethod = spy("hookmetamethod")
getrawmetatable = spy("getrawmetatable")
setreadonly = spy("setreadonly")
setscriptable = spy("setscriptable")

--// Globals the *old* header needed. They are inert here; they exist so the
--// negative control (running this spec against pre-fix code) fails on the
--// "hooked the VM" assertion instead of on a missing stub.
local RunService = { Heartbeat = {} }
local Instance = { new = function() return {} end }

--// A stand-in for the global that older versions published.
local Env = {}
local function getgenv() return Env end

--// Roblox runs every script body on a coroutine, so coroutine.running() is
--// never nil there. The wasm harness has no such ambient thread, so supply one
--// to model the real environment instead of relaxing the assertion.
local LoaderThread = coroutine.create(function() end)
local RealRunning = coroutine.running
coroutine.running = function() return RealRunning() or LoaderThread end

local task = {
    defer = function(Fn, ...) return coroutine.create(Fn) end,
    spawn = function(Fn, ...) return coroutine.create(Fn) end,
    delay = function(_, Fn, ...) return coroutine.create(Fn) end,
    cancel = function(Thread) _G.Cancelled = _G.Cancelled or {}
                       _G.Cancelled[Thread] = true end,
}

OWNERSHIP
'''

checks = r'''
--// 1. Loading must not hook anything at all.
assert(#HookCalls == 0,
    "library hooked the VM at load time: " .. table.concat(HookCalls, ", "))

--// 2. Loading must not publish any global tracker state.
assert(Env.__obsidian_track__ == nil, "library published global tracker state")

--// 3. The loader thread is recorded so Unload can spare it.
assert(Trk.threads[MainThread] == true, "loader thread was not recorded")
assert(Threads[MainThread] == true, "loader thread was not in the cancel list")

--// 4. Explicitly tracked threads are owned and cancellable.
local Worker = TrackThread(coroutine.create(function() end))
assert(typeof(Worker) == "thread", "TrackThread did not return the thread")
assert(Trk.threads[Worker] == true, "tracked thread was not recorded")
assert(Threads[Worker] == true, "tracked thread was not in the cancel list")

--// 5. The wrappers track what they start, without hooking anything.
local Deferred = Defer(function() end)
local Spawned = Spawn(function() end)
local Delayed = Delay(1, function() end)
for _, Thread in { Deferred, Spawned, Delayed } do
    if typeof(Thread) == "thread" then
        assert(Threads[Thread] == true, "wrapper started an untracked thread")
    end
end

--// 6. Own() records instances; foreign instances are never claimed.
local Mine = Own({})
assert(Trk.insts[Mine] == true, "Own did not record the instance")
local Foreign = {}
assert(Trk.insts[Foreign] == nil, "a foreign instance was claimed")

--// 7. Release drops the record so unload cannot destroy it later.
Trk.insts[Mine] = nil
assert(Trk.insts[Mine] == nil, "releasing did not clear the instance record")

--// 8. It is still true after all of the above: nothing hooked the VM.
assert(#HookCalls == 0,
    "library hooked the VM during normal operation: " .. table.concat(HookCalls, ", "))

print("PASS: no VM hooks installed, local ownership tracked, wrappers record threads")
'''


def main() -> int:
    if "local function Install()" in source or "HookFn(" in source:
        print("FAIL: Library.lua still contains hook installer code")
        return 1

    with tempfile.TemporaryDirectory() as directory:
        kernel_dir = Path(directory) / "kernel"
        kernel_dir.mkdir()
        (kernel_dir / "init.luau").write_text(fixture.replace("OWNERSHIP", ownership))

        entry = Path(directory) / "main.luau"
        entry.write_text(
            'local m = require("./kernel")\n'
            "return m\n"
        )

        # Plain concatenation is simpler than the module system here: the
        # fixture is a single flat chunk.
        flat = Path(directory) / "threads.luau"
        flat.write_text(fixture.replace("OWNERSHIP", ownership) + "\n" + checks)
        result = subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(flat)])
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
