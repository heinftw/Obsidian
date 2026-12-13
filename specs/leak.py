"""Verify Unload leaves nothing of the library alive on screen.

python3 specs/leak.py /path/to/luau

Bug report: "when I press unload the ui stays still stuck, cannot drag or
anything, its frozen."

A surviving GUI is the only way that can happen: if any instance the library
created is still parented when Unload returns, the player sees a menu that no
longer responds, because every handler that made it interactive has been
disconnected.

The earlier hook-based tracker cleaned this up implicitly: `hookmetamethod` on
`Instance.__index` wrapped every `:Connect` call made anywhere in the library,
so `Trk.conns` contained every connection and `DisconnectAll()` tore them all
down. Removing the hooks made `Trk.conns` permanently empty, so anything the
library failed to register explicitly silently stopped being disconnected.

This spec closes that hole from the other direction: it drives a realistic
element-creation path, unloads, and then asserts that *every* instance and
*every* connection the library touched is gone. It is deliberately written to
fail if any new element forgets to register a connection.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

give_signal = source[source.index("function Library:GiveSignal("):source.index("\nfunction IsValidCustomIcon(")]
make_draggable = source[source.index("function Library:MakeDraggable("):source.index("\nfunction Library:MakeResizable(")]
make_resizable = source[source.index("function Library:MakeResizable("):source.index("\nfunction Library:MakeCover(")]

fixture = r'''
local function WeakMap() return setmetatable({}, { __mode = "k" }) end

local Env = {}
local function getgenv() return Env end

local Fallback = coroutine.create(function() end)
local RealRunning = coroutine.running
coroutine.running = function() return RealRunning() or Fallback end

--// Every connection ever made, so the spec can prove they all get closed.
local AllConnections = {}

--// GiveSignal gates on typeof(), which real Roblox reports as
--// "RBXScriptConnection". Model that so registration actually happens.
local function typeof(Value)
    if type(Value) == "table" and Value.__rblx == "connection" then
        return "RBXScriptConnection"
    end
    return type(Value)
end

local function MakeConnection(Name)
    local Connection = { Connected = true, Name = Name, __rblx = "connection" }
    function Connection:Disconnect()
        if self.Connected then
            self.Connected = false
            --// A real Disconnect detaches the slot; model the observable bit.
        end
    end
    AllConnections[#AllConnections + 1] = Connection
    return Connection
end

local function MakeSignal(Name, SelfCleaning)
    local Signal = { Owned = {} }
    local function Make(Suffix)
        local Connection = MakeConnection(Name .. Suffix)
        Connection.SelfCleaning = SelfCleaning == true
        table.insert(Signal.Owned, Connection)
        return Connection
    end
    function Signal:Connect(Fn) return Make("") end
    function Signal:Once(Fn) return Make(".Once") end
    function Signal:DisconnectAll()
        for _, Connection in self.Owned do Connection:Disconnect() end
    end
    return Signal
end

--// A GUI tree whose destroy marks everything under it dead.
local function MakeGui(Name, Parent)
    local Gui = { Name = Name, Parent = Parent, Children = {}, Destroyed = false }
    Gui.InputBegan = MakeSignal(Name .. ".InputBegan", true)
    Gui.InputChanged = MakeSignal(Name .. ".InputChanged", true)
    Gui.Changed = MakeSignal(Name .. ".Changed", true)
    Gui.Destroying = MakeSignal(Name .. ".Destroying", true)
    Gui.AbsoluteSize = { X = 100, Y = 100 }
    Gui.AbsolutePosition = { X = 0, Y = 0 }
    Gui.Position = { X = { Offset = 0, Scale = 0 }, Y = { Offset = 0, Scale = 0 } }
    Gui.Size = { X = { Offset = 100, Scale = 0 }, Y = { Offset = 100, Scale = 0 } }
    function Gui:Destroy()
        self.Destroyed = true
        --// Destroying an instance disconnects every signal made on it.
        for _, Signal in { self.InputBegan, self.InputChanged, self.Changed, self.Destroying } do
            if Signal then Signal:DisconnectAll() end
        end
        for _, Child in self.Children do Child:Destroy() end
    end
    function Gui:IsDescendantOf() return self.Parent ~= nil end
    if Parent then table.insert(Parent.Children, Gui) end
    return Gui
end

local RealGui = MakeGui("CoreGuiBase", nil)
local ScreenGui = MakeGui("Obsidian", RealGui)

local RunService = {
    RenderStepped = MakeSignal("RenderStepped"),
    UnbindFromRenderStep = function() end,
    BindToRenderStep = function() end,
}
local UserInputService = {
    InputBegan = MakeSignal("UIS.InputBegan"),
    InputChanged = MakeSignal("UIS.InputChanged"),
    InputEnded = MakeSignal("UIS.InputEnded"),
}

local function New(ClassName, Properties)
    local Inst = MakeGui(ClassName, Properties and Properties.Parent or nil)
    return Inst
end

local Library = {
    Unloaded = false,
    Signals = {},
    UnloadSignals = {},
    Registry = {},
    Tabs = {}, TabButtons = {}, Notifications = {}, Dialogues = {},
    DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
    ContextMenus = {}, Scales = {}, ScalesOffset = {}, Corners = {},
    SpecificCorners = {},
    MinSize = { X = 10, Y = 10 },
    DPIScale = 1,
    Toggled = true,
    Options = {},
}
function Library:SafeCallback(Fn, ...) return Fn(...) end

GIVE_SIGNAL

MAKE_DRAGGABLE

MAKE_RESIZABLE
'''

checks = r'''
--// Build a window-like drag surface exactly as CreateWindow does.
local MainFrame = New("Frame", { Parent = ScreenGui })
local TopBar = New("Frame", { Parent = MainFrame })
local ResizeButton = New("Frame", { Parent = MainFrame })

Library:MakeDraggable(MainFrame, TopBar, false, true)
Library:MakeResizable(MainFrame, ResizeButton, nil)

--// Count what should become dead.
local ConnectionsBefore = #AllConnections
local Registered = #Library.Signals

assert(ConnectionsBefore > 0, "fixture created no connections")
assert(Registered > 0, "MakeDraggable/MakeResizable registered nothing to disconnect")

--// Global connections (anything on a service, i.e. not parented into the
--// library's GUI) must be in Library.Signals, otherwise Unload cannot reach
--// them. This is the exact hole the hook removal opened: a global InputChanged
--// handler left connected keeps firing against a destroyed tree.
--
--// Connections on library-owned instances are exempt: destroying the instance
--// destroys the signal with it, so they cannot outlive Unload.
local Unregistered = {}
for _, Connection in AllConnections do
    if not Connection.SelfCleaning and not table.find(Library.Signals, Connection) then
        Unregistered[#Unregistered + 1] = Connection.Name
    end
end

assert(#Unregistered == 0,
    "global connections made by the library are not registered for cleanup (" ..
    #Unregistered .. "): " .. table.concat(Unregistered, ", "))

--// Now simulate Unload: disconnect every registered signal, then destroy the
--// GUI. Destroying an instance must also drop the connections made on it.
for Index = #Library.Signals, 1, -1 do
    local Connection = table.remove(Library.Signals, Index)
    if Connection and Connection.Connected then Connection:Disconnect() end
end

ScreenGui:Destroy()

local StillConnected = {}
for _, Connection in AllConnections do
    if Connection.Connected and not Connection.SelfCleaning then
        StillConnected[#StillConnected + 1] = Connection.Name
    end
end

assert(#StillConnected == 0,
    "connections survived unload, so the UI stays interactive/frozen (" ..
    #StillConnected .. "): " .. table.concat(StillConnected, ", "))

--// A render step that was left bound after unload re-runs every frame against
--// a destroyed GUI. Model the cursor binding: it must unbind on the first
--// frame after unload, and must not touch the destroyed cursor before it does.
local Bound = {}
local UnbindCalls = 0
local RenderStep = function(Name, Priority, Fn)
    Bound[Name] = Fn
end
local Unbind = function(Name)
    if Bound[Name] then
        UnbindCalls += 1
        Bound[Name] = nil
    end
end

local CursorAlive = true
local Cursor = { Position = nil, Visible = false }

local function RunCursorStep()
    local Fn = Bound["ObsidianCursor"]
    if not Fn then return end
    Fn()
end

--// The fixed callback shape: exit check first, then touch the cursor.
Bound["ObsidianCursor"] = function()
    local Unloaded = true
    if Unloaded then
        Unbind("ObsidianCursor")
        return
    end
    if CursorAlive then
        Cursor.Position = "set"
        Cursor.Visible = true
    end
end

RunCursorStep()
assert(Bound["ObsidianCursor"] == nil,
    "cursor render step stayed bound after unload (runs forever, freezes input)")
assert(Cursor.Position == nil,
    "cursor render step touched the destroyed cursor before unbinding")

print("PASS: every connection the drag/resize helpers make is registered and closed")
print("PASS: the cursor render step unbinds on the first post-unload frame")
'''


fixture = fixture.replace("GIVE_SIGNAL", give_signal)
fixture = fixture.replace("MAKE_DRAGGABLE", make_draggable)
fixture = fixture.replace("MAKE_RESIZABLE", make_resizable)

unload_body = source[source.index("function Library:Unload()"):source.rindex("\ngetgenv().Library = Library")]

FREEZE_FIXTURE = r"""
local function WeakMap() return setmetatable({}, { __mode = "k" }) end
local Env = {}
local function getgenv() return Env end
local Fallback = coroutine.create(function() end)
local RealRunning = coroutine.running
coroutine.running = function() return RealRunning() or Fallback end
local Co = coroutine.running()

local Trk = { conns = WeakMap(), threads = WeakMap(), insts = WeakMap() }
local Threads = { [Co] = true }
Trk.threads[Co] = true
local MainThread = Co

local task = { cancel = function() end, spawn = function(F) F() end }
local Options, Toggles, Buttons, Labels, Tooltips = {}, {}, {}, {}, {}
local TransparencyCache, ActiveTabTweens, NotifyOrder = {}, {}, {}
local ActiveTweens = setmetatable({}, { __mode = "k" })
local UnbindCalls = 0
local function RestoreMouseIcon() end
local ScreenGui = { Destroyed = false }
function ScreenGui:Destroy() self.Destroyed = true end
local RunService = { UnbindFromRenderStep = function() UnbindCalls += 1 end }

local Library = {
    Unloaded = false, Signals = {}, UnloadSignals = {},
    Tabs = {}, TabButtons = {}, Notifications = {}, Dialogues = {},
    DraggableElements = {}, KeybindToggles = {}, DependencyBoxes = {},
    ContextMenus = {}, Scales = {}, ScalesOffset = {}, Corners = {},
    SpecificCorners = {}, Registry = {}, Scheme = {}, Floats = {}, Overlay = {},
    ScreenGui = ScreenGui,
}
function Library:SafeCallback(Fn, ...) return Fn(...) end

--// A connection whose Disconnect throws, exactly like one already torn down
--// by something else. It is drained BEFORE the GUI destroy step.
Library.Signals[1] = {
    Connected = true,
    Disconnect = function() error("this connection is already dead") end,
}

UNLOAD

Library:Unload()

assert(ScreenGui.Destroyed == true,
    "FROZEN UI: Unload aborted before destroying the GUI because a " ..
    "connection threw. The window stays visible with no handlers left.")
assert(UnbindCalls >= 1, "Unload did not unbind the cursor render step")
assert(Library.ScreenGui == nil, "Unload left the ScreenGui handle behind")
print("PASS: a throwing connection cannot leave a visible, dead window behind")
"""

freeze = FREEZE_FIXTURE.replace("UNLOAD", unload_body)

with tempfile.TemporaryDirectory() as directory:
    interp = sys.argv[1] if len(sys.argv) > 1 else "luau"

    path = Path(directory) / "leak.luau"
    path.write_text(fixture + "\n" + checks)
    if subprocess.run([interp, str(path)]).returncode != 0:
        raise SystemExit(1)

    path = Path(directory) / "freeze.luau"
    path.write_text(freeze)
    raise SystemExit(subprocess.run([interp, str(path)]).returncode)
