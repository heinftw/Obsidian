"""Verify tweens and the tracker are released on unload.

python3 specs/tweens.py /path/to/luau

The library creates ~90 tweens, some repeating forever (loading spinner).
A tween keeps its target instance alive and keeps running after the GUI is
destroyed, so unload must cancel all of them. The thread tracker must also
drop its pending ring and its shared maps.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

def block(name: str) -> str:
    start = source.index(f"function {name}(")
    end = source.index("\nend\n", start) + len("\nend\n")
    return source[start:end]

track_tween_start = source.index("local function TrackTween")
stop_tween_start = source.index("local function StopTween")
track_tween = source[track_tween_start:stop_tween_start]
stop_tween_end = source.index("\nend\n", source.index("local function StopTween(")) + len("\nend\n")
stop_tween = source[stop_tween_start:stop_tween_end]

unload_start = source.index("function Library:Unload()")
unload = source[unload_start:source.rindex("\ngetgenv().Library = Library")]

fixture = r'''
--// Plain Luau has no Roblox Enum; only PlaybackState is referenced here.
local Enum = { PlaybackState = { Playing = "Playing", Completed = "Completed" } }

local function fixture()
    local Env = {}
    local function getgenv() return Env end
    local Fallback = coroutine.create(function() end)
    local Running = coroutine.running
    coroutine.running = function() return Running() or Fallback end
    local Trk = { conns = {}, threads = {}, insts = {} }
    local Track = {
        owners = {},
        trackers = { [Trk] = true },
        pendingRefs = setmetatable({}, { __mode = "k" }),
        pending = { "a-pending-instance", "a-pending-conn" },
        pn = 2,
    }
    local task = { cancel = function() end, spawn = function(Fn) Fn() end }
    local function Uninstall() end
    local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
    local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
    --// Tween registry lives at module scope in Library.lua.
    local ActiveTweens = setmetatable({}, { __mode = "k" })
    local function RestoreMouseIcon() end
    local ScreenGui = { Destroy = function() end }

    local Created, Cancelled, Destroyed = {}, {}, {}
    local TweenService = {
        Create = function(Target, Info, Props)
            local Tween = { PlaybackState = Enum.PlaybackState.Playing }
            Tween.Target = Target
            Tween.Play = function() end
            --// Called both as `Tween:Cancel()` and `pcall(Tween.Cancel, Tween)`.
            Tween.Cancel = function() table.insert(Cancelled, Tween) end
            Tween.Destroy = function() table.insert(Destroyed, Tween) end
            Tween.Completed = { Once = function() return false end }
            table.insert(Created, Tween)
            return Tween
        end,
    }

    local Library = {
        Unloaded = false, Signals = {}, UnloadSignals = {},
        Tabs = {}, TabButtons = {}, Notifications = {}, Dialogues = {},
        DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
        ContextMenus = {}, Scales = {}, ScalesOffset = {}, Corners = {},
        SpecificCorners = {}, Registry = {}, Scheme = { AccentColor = "x" },
        Floats = {}, Overlay = {},
    }

    function Library:SafeCallback(Fn, ...) return Fn(...) end

    --// Real tween helpers, installed in scope.
    TWEEN_HELPERS

    --// Real Unload, installed in scope.
    LIBRARY_UNLOAD_SOURCE

    Env.Library = Library
    return {
        Library = Library, Env = Env, Trk = Trk, Track = Track,
        TweenService = TweenService, Created = Created,
        Cancelled = Cancelled, Destroyed = Destroyed, StopTween = StopTween,
        TrackTween = TrackTween,
    }
end
'''

helpers = track_tween + "\n" + stop_tween

checks = r'''
local F = fixture()
local Library, TweenService = F.Library, F.TweenService
local StopTween = F.StopTween
local TrackTween = F.TrackTween

--// Build tweens the way the library does.
local Spinner = TrackTween(TweenService.Create(nil, Library, { Rotation = 360 }))
local Hover = TrackTween(TweenService.Create(nil, Library, { Transparency = 0 }))
assert(#F.Created == 2, "fixture did not create tweens")

--// A tween that already stopped must not stay registered.
StopTween(Hover)
assert(#F.Cancelled == 1, "StopTween did not cancel the running tween")

Library:Unload()

--// The spinner was still playing and must be cancelled and destroyed.
assert(#F.Destroyed >= 1, "unload did not destroy live tweens")
local SpinnerCancelled = false
for _, Tween in ipairs(F.Cancelled) do
    if Tween == Spinner then SpinnerCancelled = true end
end
assert(SpinnerCancelled, "unload did not cancel the repeating tween")

--// The shared tracker must be gone and its pending ring emptied.
assert(F.Env.__obsidian_track__ == nil, "unload left the tracker global behind")
local PendingCount = 0
for _ in pairs(F.Track.pending) do PendingCount += 1 end
assert(PendingCount == 0, "unload left " .. PendingCount .. " pending tracker entries")

print("PASS: unload cancels live tweens and clears the tracker")
'''

fixture = fixture.replace("    TWEEN_HELPERS", "\n".join("    " + l for l in helpers.splitlines()))
fixture = fixture.replace("    LIBRARY_UNLOAD_SOURCE", "\n".join("    " + l for l in unload.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "tweens.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
