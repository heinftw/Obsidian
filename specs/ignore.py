"""Run SaveManager ignore-list regressions: python3 specs/ignore.py /path/to/luau.

The setup pattern every Obsidian script uses is

    SaveManager:IgnoreThemeSettings()
    SaveManager:SetIgnoreIndexes({ "MyKeybind" })

so ignore calls must compose. Extracts the real functions and checks that they
add rather than clobber, and that ClearIgnoreIndexes can undo them.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "addons/SaveManager.lua").read_text()

def extract(name: str) -> str:
    start = source.index(f"function SaveManager:{name}(")
    end = source.index("\nend\n", start) + len("\nend\n")
    return source[start:end]

blocks = "\n".join(extract(name) for name in ("SetIgnoreIndexes", "ClearIgnoreIndexes", "IgnoreThemeSettings"))
theme_list_start = source.index("SaveManager.ThemeSettingsIndexes = {")
theme_list_end = source.index("}\n", theme_list_start) + 2
theme_list = source[theme_list_start:theme_list_end]

script = f'''
local function typeof(value)
    return type(value)
end

local SaveManager = {{
    Ignore = {{}},
}}

{theme_list}

{blocks}

local ThemeKeys = {{ "BackgroundColor", "FontFace", "ThemeManager_ThemeList" }}
local function Count(list)
    local total = 0
    for _ in pairs(list) do total += 1 end
    return total
end

--// The documented setup order must keep the theme ignores.
SaveManager:IgnoreThemeSettings()
assert(Count(SaveManager.Ignore) == #SaveManager.ThemeSettingsIndexes, "IgnoreThemeSettings set the wrong count")

SaveManager:SetIgnoreIndexes({{ "ENTMenuBind" }})
assert(SaveManager.Ignore.ENTMenuBind, "user keybind was not ignored")
for _, key in ThemeKeys do
    assert(SaveManager.Ignore[key], "SetIgnoreIndexes clobbered theme ignore " .. key)
end
assert(Count(SaveManager.Ignore) == #SaveManager.ThemeSettingsIndexes + 1, "unexpected ignore count")

--// A second call adds again and is idempotent for repeats.
SaveManager:SetIgnoreIndexes({{ "ENTShowFov", "ENTMenuBind" }})
assert(SaveManager.Ignore.ENTShowFov and SaveManager.Ignore.ENTMenuBind, "second call did not add")
assert(Count(SaveManager.Ignore) == #SaveManager.ThemeSettingsIndexes + 2, "repeat key duplicated")

--// ClearIgnoreIndexes removes exactly the named keys.
SaveManager:ClearIgnoreIndexes({{ "ENTMenuBind" }})
assert(SaveManager.Ignore.ENTMenuBind == nil, "clear did not remove key")
assert(SaveManager.Ignore.ENTShowFov, "clear removed an unrelated key")
assert(SaveManager.Ignore.BackgroundColor, "clear removed a theme key")

--// Append = false still allows a deliberate hard reset.
SaveManager:SetIgnoreIndexes({{ "OnlyThis" }}, false)
assert(Count(SaveManager.Ignore) == 1 and SaveManager.Ignore.OnlyThis, "explicit reset failed")

--// Nil entries in the list must not throw.
SaveManager:SetIgnoreIndexes({{}} )

print("PASS: ignore lists compose, clear, and reset explicitly")
'''

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "ignore.luau"
    path.write_text(script)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(path)], check=True)
