"""Run option validation regressions: python3 specs/validate.py /path/to/luau.

Verifies that Library:Validate never returns the shared template table and
that numeric input guards reject values that used to corrupt state.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(__file__).resolve().parents[1] / "Library.lua").read_text()

validate = source[source.index("function Library:Validate("):source.index("--// Creator Functions")]
dpi = source[source.index("function Library:SetDPIScale("):source.index("function Library:GiveSignal(")]

fixture = r"""
local function fixture()
    local Vector2 = {}
    Vector2.new = function(X, Y)
        return setmetatable({X = X, Y = Y}, {
            __mul = function(self, scalar)
                return Vector2.new(self.X * scalar, self.Y * scalar)
            end,
        })
    end
    local Library = {
        OriginalMinSize = Vector2.new(480, 360),
        DPIScale = 1,
        MinSize = Vector2.new(480, 360),
        Scales = {},
        ScalesOffset = {},
        Notifications = {},
    }
    local Options = {}
    local Templates = {
        Toggle = {
            Text = "Toggle",
            Default = true,
            Callback = function() end,
            Changed = function() end,
            Disabled = false,
            Visible = true,
            Nested = { A = 1 },
        },
    }

    local function typeof(value)
        if type(value) == "table" then return "table" end
        return type(value)
    end
"""

checks = r"""
    return Library, Templates, Options
end

local Library, Templates, Options = fixture()

-- Calling Validate with nil must produce an independent copy, not the template.
local First = Library:Validate(nil, Templates.Toggle)
local Second = Library:Validate(nil, Templates.Toggle)
assert(First ~= Templates.Toggle, "Validate returned the shared template")
assert(Second ~= First, "Validate returned the same table twice")
assert(First.Text == "Toggle" and First.Nested.A == 1, "template defaults missing from copy")

First.Text = "Changed"
First.Nested.A = 99
assert(Templates.Toggle.Text == "Toggle", "mutating the copy changed the template")
assert(Templates.Toggle.Nested.A == 1, "mutating a nested copy changed the template")

-- Partial input keeps given values and fills the rest.
local Partial = Library:Validate({Text = "Mine", Disabled = true}, Templates.Toggle)
assert(Partial.Text == "Mine" and Partial.Disabled == true, "Validate dropped caller values")
assert(Partial.Visible == true and Partial.Default == true, "Validate did not fill defaults")
assert(Templates.Toggle.Disabled == false, "Validate wrote caller values into the template")

-- Non-table input should still get defaults.
local FromString = Library:Validate("invalid", Templates.Toggle)
assert(typeof(FromString) == "table" and FromString.Text == "Toggle", "Validate mishandled non-table input")

-- DPI guard: invalid values are ignored, out-of-range values clamp.
local Minimum = 10 / 100
Library:SetDPIScale(0)
assert(Library.DPIScale == Minimum, "SetDPIScale did not clamp 0")
Library:SetDPIScale(-50)
assert(Library.DPIScale == Minimum, "SetDPIScale did not clamp a negative value")
Library:SetDPIScale(0/0)
assert(Library.DPIScale == Minimum, "SetDPIScale accepted NaN")
Library:SetDPIScale(nil)
assert(Library.DPIScale == Minimum, "SetDPIScale accepted nil")
Library:SetDPIScale(150)
assert(math.abs(Library.DPIScale - 1.5) < 0.0001, "SetDPIScale rejected a valid value")

print("PASS: template isolation and DPI validation")
"""

with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / "validate.luau"
    script.write_text(fixture + "\n" + validate + "\n" + dpi + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(script)], check=True)
