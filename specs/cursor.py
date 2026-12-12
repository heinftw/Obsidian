"""Verify the system cursor is never left hidden in-game.

python3 specs/cursor.py /path/to/luau

Reports of "the in-game cursor disappears but comes back while the menu is
open" came from re-capturing UserInputService.MouseIconEnabled on every window
open. That captured whatever transient value the game had at that moment
(lock-on cameras, cinematics, tool equips), and restoring it later left the
cursor hidden outside the menu. The library must capture once, only write a
state it owns, and make RestoreMouseIcon idempotent.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

start = source.index("local MouseIconOverridden = false")
end = source.index("--// Notification \\\\--", start)
cursor_helpers = source[start:end]

fixture = r'''
local function fixture(InitialEnabled)
    local Env = {}
    local function getgenv() return Env end
    local UserInputService = { MouseIconEnabled = InitialEnabled }
    local Unbound = {}
    local RunService = {
        UnbindFromRenderStep = function(_, Name) Unbound[#Unbound + 1] = Name end,
    }
    local Cursor = { Visible = false }
    local Library = {
        OriginalMouseIconEnabled = UserInputService.MouseIconEnabled,
        ShowCursorBinding = "ObsidianCursorTest",
    }

    CURSOR_HELPERS

    return {
        Env = Env, UserInputService = UserInputService, RunService = RunService,
        Cursor = Cursor, Library = Library, Unbound = Unbound,
        SetMouseIconVisible = SetMouseIconVisible,
        RestoreMouseIcon = RestoreMouseIcon,
    }
end
'''

checks = r'''
--// 1. Closing the menu restores the cursor the game had at startup, even if
--//    the game hid the cursor while the menu was closed.
local F = fixture(true)
F.UserInputService.MouseIconEnabled = false      -- game hides it (lock-on)
F.SetMouseIconVisible(true)                      -- menu opens: cursor shown
assert(F.UserInputService.MouseIconEnabled == true, "menu should show the cursor")
F.RestoreMouseIcon()                             -- menu closes
assert(F.UserInputService.MouseIconEnabled == true,
    "cursor was not restored: game-visible state lost after closing the menu")

--// 2. Re-opening and closing repeatedly keeps the original state.
for _ = 1, 5 do
    F.SetMouseIconVisible(true)
    F.RestoreMouseIcon()
    assert(F.UserInputService.MouseIconEnabled == true, "repeated open/close lost the cursor")
end

--// 3. Restore is idempotent: the render step may call it every frame.
F.RestoreMouseIcon()
F.RestoreMouseIcon()
assert(F.UserInputService.MouseIconEnabled == true, "repeated restore clobbered the state")

--// 4. If the library never overrode the icon, restore must not write at all.
local G = fixture(true)
G.UserInputService.MouseIconEnabled = false      -- something else hid it
G.RestoreMouseIcon()
assert(G.UserInputService.MouseIconEnabled == false,
    "restore wrote a state the library never owned")

--// 5. A library constructed while the cursor was already hidden restores
--//    exactly that value, and nothing else.
local H = fixture(false)
H.SetMouseIconVisible(true)
H.RestoreMouseIcon()
assert(H.UserInputService.MouseIconEnabled == false,
    "restore should return to the construction-time value")

--// 6. Restore always clears the custom cursor and unbinds the render step.
local I = fixture(true)
I.SetMouseIconVisible(false)
I.Cursor.Visible = true
I.RestoreMouseIcon()
assert(I.Cursor.Visible == false, "custom cursor stayed visible after restore")
assert(#I.Unbound > 0, "render step was not unbound")

print("PASS: cursor state is captured once, owned, restored idempotently")
'''

fixture = fixture.replace("    CURSOR_HELPERS", "\n".join("    " + l for l in cursor_helpers.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "cursor.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
