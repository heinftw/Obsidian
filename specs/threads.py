"""Run thread-ownership regressions: python3 specs/threads.py /path/to/luau.

Runs the library's real hook installer against a fake `coroutine`/`task`
namespace and verifies that resuming a thread that belongs to someone else
never transfers ownership, while threads created inside the library are
adopted and cancelled on unload.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(__file__).resolve().parents[1] / "Library.lua").read_text()

start = source.index("local function WeakMap()")
end = source.index("local MainThread = coroutine.running()")
tracker = source[start:end]

fixture = r'''
local RealCoroutine = coroutine

-- Replaceable globals used by the extracted tracker. `hookfunction` patches
-- the field so the extracted code and the checks share one implementation.
local function makeNamespace(fields)
    local Namespace = {}
    for Name, Fn in fields do
        Namespace[Name] = Fn
    end
    return Namespace
end

task = makeNamespace({
    spawn = function(Fn, ...)
        local Thread = RealCoroutine.create(Fn)
        RealCoroutine.resume(Thread, ...)
        return Thread
    end,
    defer = function(Fn, ...)
        local Thread = RealCoroutine.create(Fn)
        RealCoroutine.resume(Thread, ...)
        return Thread
    end,
    delay = function(_, Fn, ...)
        local Thread = RealCoroutine.create(Fn)
        RealCoroutine.resume(Thread, ...)
        return Thread
    end,
    cancel = function() end,
})

coroutine = makeNamespace({
    create = RealCoroutine.create,
    resume = RealCoroutine.resume,
    wrap = RealCoroutine.wrap,
    running = RealCoroutine.running,
    close = RealCoroutine.close,
    status = RealCoroutine.status,
    yield = RealCoroutine.yield,
})

local function hookfunction(Target, Replacement)
    for _, Namespace in {task, coroutine, Instance} do
        for Name, Value in Namespace do
            if Value == Target then
                Namespace[Name] = Replacement
                return Target
            end
        end
    end

    return Target
end

local function hookmetamethod()
    error("unsupported in spec")
end

Instance = {new = function()
    return {}
end}

typeof = type

local Env = {}
local function getgenv()
    return Env
end
'''

checks = r'''
--// Install() already ran at the end of the extracted tracker code.
assert(Track.installed == true, "hook installation did not report success")

local function runWith(Owner, Fn)
    local Thread = coroutine.create(Fn)
    Track.owners[Thread] = Owner
    coroutine.resume(Thread)
    return Thread
end

-- A thread created by another script (no owner here) must not be claimed just
-- because our code resumes it.
local Foreign = coroutine.create(function() end)
local ForeignOwner = {threads = {}}
Track.owners[Foreign] = ForeignOwner
runWith(Trk, function()
    coroutine.resume(Foreign)
end)
assert(Track.owners[Foreign] == ForeignOwner, "resume hook stole a foreign thread")
assert(Trk.threads[Foreign] == nil, "foreign thread was recorded as owned")

-- Threads created inside our execution are attributed through the shared
-- pending buffer immediately (no resume required).
local Created
runWith(Trk, function()
    Created = coroutine.create(function() end)
end)
assert(Created ~= nil, "coroutine.create was not observed")
assert(Trk.threads[Created] == true, "library-created thread was not tracked for cleanup")
assert(Track.pendingRefs[Created] == nil, "owned thread was also left pending")

-- A thread created by an unowned coroutine is adopted when that creator is
-- later claimed and it gets resumed by the owner.
local CreatorCo = coroutine.create(function() end)
local Deferred
RecordThread(nil, CreatorCo, nil)
Deferred = coroutine.create(function() end)
Track.pendingRefs[Deferred] = CreatorCo
Track.owners[CreatorCo] = Trk
runWith(Trk, function()
    coroutine.resume(Deferred)
end)
assert(Track.owners[Deferred] == Trk, "thread created by a now-owned coroutine was not adopted")

-- Corruption helper used by the tracker: creating inside another tracker's
-- execution leaves it for that tracker instead.
local OtherOwner = {threads = {}}
Track.trackers[OtherOwner] = true
local Other
runWith(OtherOwner, function()
    Other = coroutine.create(function() end)
end)
assert(OtherOwner.threads[Other] == true, "second tracker did not track its own thread")
assert(Trk.threads[Other] == nil, "second tracker's thread leaked into ours")

-- That other tracker's thread must never be adopted by ours on resume.
runWith(Trk, function()
    coroutine.resume(Other)
end)
assert(Track.owners[Other] ~= Trk, "resume adopted another tracker's thread")

-- A thread created while no library code was executing stays unowned even
-- when a library callback later resumes it.
local Unknown = coroutine.create(function() end)
assert(Track.pendingRefs[Unknown] == nil, "unowned thread was marked pending")
runWith(Trk, function()
    coroutine.resume(Unknown)
end)
assert(Track.owners[Unknown] == nil, "unknown thread was incorrectly adopted")
assert(Trk.threads[Unknown] == nil, "unknown thread was recorded for cleanup")

-- task.spawn workers created inside the library are tracked.
local Worker
runWith(Trk, function()
    Worker = task.spawn(function() end)
end)
assert(Track.owners[Worker] == Trk, "task.spawn worker was not attributed")
assert(Trk.threads[Worker] == true, "task.spawn worker was not tracked")

-- Instances created inside the library are tracked; others are not.
local OwnedInst
runWith(Trk, function()
    OwnedInst = Instance.new("Frame")
end)
assert(Trk.insts[OwnedInst] == true, "owned instance was not tracked")

local ForeignInst = Instance.new("Frame")
assert(Trk.insts[ForeignInst] == nil, "foreign instance was tracked")

print("PASS: resume ownership, worker adoption and foreign thread safety")
'''

with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / "threads.luau"
    script.write_text(fixture + "\n" + tracker + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(script)], check=True)
