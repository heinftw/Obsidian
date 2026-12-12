"""Verify a reload is clean: no hook bookkeeping survives an unload.

python3 specs/reload.py /path/to/luau

Unload used to reach into a shared tracker global, uninstall process-wide hooks
and clear a pending-reference ring before dropping the global. All of that is
gone: ownership maps live on the instance, so unload has no global state to
restore and a reload starts from an empty slate.

Two things must hold:

1. A clean load publishes no global tracker and touches no hook function.
2. A load that *finds* stale hook bookkeeping from an older version undoes
   those hooks and clears the fields, instead of adopting them and keeping the
   client hooked forever.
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

preamble = r'''
local Env = {}
local function getgenv() return Env end

--// Stand-in hook functions. Recording a restore is how the spec proves stale
--// state was undone rather than resumed.
local Restored = {}
hookfunction = function(Target, Prev) Restored[#Restored + 1] = tostring(Target) end
hookmetamethod = function(Target, Name, Prev) Restored[#Restored + 1] = tostring(Name) end

local RunService = { Heartbeat = {} }
local Instance = { new = function() return {} end }

--// Roblox script bodies run on a coroutine; the wasm harness has no ambient
--// one, so model the real environment rather than relaxing the code.
local LoaderThread = coroutine.create(function() end)
local RealRunning = coroutine.running
coroutine.running = function() return RealRunning() or LoaderThread end

local task = {
    defer = function(Fn, ...) return coroutine.create(Fn) end,
    spawn = function(Fn, ...) return coroutine.create(Fn) end,
    delay = function(_, Fn, ...) return coroutine.create(Fn) end,
}
'''

clean_checks = r'''
--// 1. A clean load publishes nothing global and touches no hook function.
assert(Env.__obsidian_track__ == nil, "clean load published tracker state")
assert(#Restored == 0, "clean load called a hook function")

--// 2. Ownership is instance-local: each load gets its own maps.
assert(typeof(Trk) == "table", "load did not create an ownership table")
assert(typeof(Trk.insts) == "table", "load did not create an instance map")
assert(typeof(Threads) == "table", "load did not create a thread list")

print("PASS: clean load installs no hooks and publishes no global tracker")
'''

stale_checks = r'''
--// 3. Stale bookkeeping from an older version is undone, not adopted.
assert(#Restored == 2,
    "expected both stale hooks to be restored, restored " .. #Restored)
assert(Env.__obsidian_track__.installed == false, "stale installed flag survived")
assert(Env.__obsidian_track__.owners == nil, "stale owners table survived")
assert(Env.__obsidian_track__.pending == nil, "stale pending ring survived")
assert(Env.__obsidian_track__.pendingRefs == nil, "stale pendingRefs survived")
assert(Env.__obsidian_track__.trackers == nil, "stale tracker set survived")
assert(#Env.__obsidian_track__.hooks == 0, "stale hook list was not cleared")

print("PASS: stale hook bookkeeping is undone and cleared on load")
'''


def run(script_text: str) -> int:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "reload.luau"
        path.write_text(script_text)
        return subprocess.run(
            [sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)]
        ).returncode


def main() -> int:
    if "local function Install()" in source:
        print("FAIL: Library.lua still contains the hook installer")
        return 1

    clean = preamble + "\n" + bootstrap + "\n" + clean_checks
    if run(clean) != 0:
        return 1

    stale_state = r'''
Env.__obsidian_track__ = {
    installed = true,
    hooks = {
        { Meta = true, Target = RunService.Heartbeat, Name = "__index", Prev = function() end },
        { Target = function() end, Prev = function() end },
    },
    owners = {}, pending = {}, pendingRefs = {}, pn = 0, trackers = {},
}
'''
    stale = preamble + "\n" + stale_state + "\n" + bootstrap + "\n" + stale_checks
    return run(stale)


if __name__ == "__main__":
    raise SystemExit(main())
