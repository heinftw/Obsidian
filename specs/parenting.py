"""Run GUI ownership/parenting regressions: python3 specs/parenting.py /path/to/luau."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(__file__).resolve().parents[1] / 'Library.lua').read_text()
parenting = source[source.index('local function SafeParentUI('):source.index('\nlocal function ParentUI(')]
fixture = r'''
local game = {}
local function node(Parent)
    local Object = {Parent = Parent}
    function Object:IsDescendantOf(Ancestor)
        local Current = self.Parent
        while Current do
            if Current == Ancestor then return true end
            Current = Current.Parent
        end
        return false
    end
    function Object:Destroy()
        self.Destroyed = true
        self.Parent = nil
    end
    return Object
end
local CoreGui = node(game)
local PlayerGui = node(game)
local Library = {LocalPlayer = {WaitForChild = function() return PlayerGui end}}
local Trk = {insts = {}}
'''
checks = r'''
-- Simulate gethui lazily creating its cached container through hooked Instance.new.
local HiddenRoot
local function gethui()
    if not HiddenRoot then
        HiddenRoot = node(CoreGui)
        Trk.insts[HiddenRoot] = true
    end
    return HiddenRoot
end
local First = node(nil)
Trk.insts[First] = true
SafeParentUI(First, gethui)
assert(First.Parent == HiddenRoot, "valid hidden UI should still be used")
assert(not Trk.insts[HiddenRoot], "executor's cached hidden UI was claimed for destruction")
assert(Trk.insts[First], "library's own GUI must remain owned")
-- This is the instance destruction pass from unload.
for Inst in pairs(Trk.insts) do Inst:Destroy() end
assert(not HiddenRoot.Destroyed, "unload destroyed the shared hidden UI root")
local Second = node(nil)
SafeParentUI(Second, gethui)
assert(Second:IsDescendantOf(game), "second execution parented the UI outside the game")

-- A root cached by an already-broken older version must not be reused.
HiddenRoot:Destroy()
local Recovered = node(nil)
SafeParentUI(Recovered, gethui)
assert(Recovered.Parent == CoreGui, "detached gethui root needs a live fallback")

local Failed = node(nil)
SafeParentUI(Failed, function() error("gethui unavailable") end)
assert(Failed.Parent == PlayerGui, "parent lookup error must retain the PlayerGui fallback")
local Missing = node(nil)
SafeParentUI(Missing, function() return nil end)
assert(Missing:IsDescendantOf(game), "nil hidden UI must not leave the GUI detached")
print("PASS: shared root ownership, repeat execution, detached root recovery and parent fallbacks")
'''
with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / 'parenting.luau'
    script.write_text(fixture + '\n' + parenting + '\n' + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else 'luau', str(script)], check=True)
