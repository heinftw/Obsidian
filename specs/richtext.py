"""Verify tooltip/label measurement never throws on malformed rich text.

python3 specs/richtext.py /path/to/luau

Roblox's GetTextBoundsAsync raises "Error parsing rich text" when RichText is
enabled and the string contains a stray "<", ">" or bare "&". Tooltip text is
caller-supplied, so hovering such an element used to spam that error twice per
hover. GetTextBounds must survive any input.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "Library.lua").read_text()

start = source.index("function Library:GetTextBounds(")
end = source.index("\nend\n", start) + len("\nend\n")
get_text_bounds = source[start:end]

fixture = r'''
local function MakeEnv(Mode)
    local Calls = { RichText = {}, Text = {} }

    local function newVector2(X, Y)
        return setmetatable({ X = X, Y = Y }, {
            __tostring = function(self) return self.X .. ", " .. self.Y end,
        })
    end

    local function typeof(value)
        --// Minimal Roblox-style typeof for the values this function touches.
        if type(value) == "table" and rawget(value, "X") and rawget(value, "Y") then
            return "Vector2"
        end
        return type(value)
    end

    local Instance = {
        new = function(ClassName)
            assert(ClassName == "GetTextBoundsParams", "unexpected class " .. tostring(ClassName))
            return {}
        end,
    }

    local workspace = { CurrentCamera = { ViewportSize = { X = 1280, Y = 720 } } }

    local TextService = {}
    function TextService:GetTextBoundsAsync(Params)
        table.insert(Calls.RichText, Params.RichText)
        table.insert(Calls.Text, Params.Text)

        --// Model Roblox's parser: every tag must be a recognised RichText tag
        --// (name plus well-formed attributes), and every "&" must be an entity
        --// such as &amp;. "<Shift>" is balanced but still invalid.
        if Params.RichText then
            local text = Params.Text
            local Valid = {
                b = true, i = true, u = true, s = true, br = true,
                font = true, stroke = true, color = true, size = true,
                ["font-family"] = true, ["font-weight"] = true,
            }
            for Tag in text:gmatch("<([^>]*)>") do
                --// Skip the optional closing slash, then read the tag name.
                local _, Name = Tag:match("^%s*(/?)%s*([%w%-]+)")
                if not Name or not Valid[Name:lower()] then
                    error("Error parsing rich text")
                end
            end
            local OpenCount = select(2, text:gsub("<", ""))
            local CloseCount = select(2, text:gsub(">", ""))
            if OpenCount ~= CloseCount then
                error("Error parsing rich text")
            end
            --// Scan only ampersands: find each "&" and check the entity span.
            local SearchFrom = 1
            while true do
                local AmpAt = text:find("&", SearchFrom, true)
                if not AmpAt then
                    break
                end

                local Span = text:match("^&%a+;", AmpAt)
                if not Span then
                    error("Error parsing rich text")
                end

                SearchFrom = AmpAt + #Span
            end
        end

        if Mode == "blocked" then
            error("GetTextBoundsAsync is not allowed")
        end

        return newVector2(#Params.Text * 7, 18)
    end

    return { Instance = Instance, workspace = workspace, TextService = TextService,
             typeof = typeof, Calls = Calls, Vector2 = newVector2 }
end

local function Run(Env, Text)
    local Library = { DPIScale = 1 }
    local Instance, workspace, TextService, typeof = Env.Instance, Env.workspace, Env.TextService, Env.typeof

    LIBRARY_GET_TEXT_BOUNDS

    return Library:GetTextBounds(Text, "Font", 16)
end
'''

checks = r'''
--// 1. Plain text measures normally and uses RichText first.
local Env = MakeEnv("ok")
local X, Y = Run(Env, "Simple tooltip")
assert(type(X) == "number" and type(Y) == "number", "plain text did not return numbers")
assert(Env.Calls.RichText[1] == true, "measurement should try RichText first")

--// 2. Malformed markup must not throw, and must retry with RichText off.
for _, Bad in {
    "Hold <Shift> to sprint",      -- bogus tag
    "Damage > 100",                -- stray >
    "Aim & Fire",                  -- bare ampersand
    "<unclosed",                   -- unbalanced <
    "closing>",                    -- unbalanced >
} do
    Env = MakeEnv("ok")
    local Ok, err = pcall(Run, Env, Bad)
    assert(Ok, "GetTextBounds threw on " .. string.format("%q", Bad) .. ": " .. tostring(err))
    assert(#Env.Calls.RichText == 2, "should retry exactly once for " .. string.format("%q", Bad))
    assert(Env.Calls.RichText[1] == true and Env.Calls.RichText[2] == false,
        "retry must disable RichText for " .. string.format("%q", Bad))
end

--// 3. Valid markup still measures through the RichText path.
Env = MakeEnv("ok")
local OkValid = pcall(Run, Env, "Toggle <b>fast</b> aim")
assert(OkValid, "valid markup should not throw")
assert(#Env.Calls.RichText == 1, "valid markup must not need the fallback")

--// 4. A hard failure (blocked API) falls back to a character estimate.
Env = MakeEnv("blocked")
local OkBlocked, EX, EY = pcall(Run, Env, "Any text at all")
assert(OkBlocked, "blocked measurement should not throw: " .. tostring(EX))
assert(EX > 0 and EY > 0, "fallback estimate returned no size")

print("PASS: text measurement survives malformed rich text and API failures")
'''

fixture = fixture.replace("    LIBRARY_GET_TEXT_BOUNDS", "\n".join("    " + l for l in get_text_bounds.splitlines()))

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "richtext.luau"
    path.write_text(fixture + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
