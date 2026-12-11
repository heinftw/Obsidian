"""Run addon path-validation regressions: python3 specs/addons.py /path/to/luau.

Executes the real IsValidFolderPath / IsValidFileName / IsValidThemeName
helpers from the addons against traversal and separator inputs.
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
save = (root / "addons/SaveManager.lua").read_text()
theme = (root / "addons/ThemeManager.lua").read_text()


def extract(source: str, start: str, end: str) -> str:
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


save_helpers = extract(save, "local function Trim(", "--// Folder helper")
theme_helpers = extract(theme, "local function Trim(", "--// Contrast helpers")

fixture = r'''
local function typeof(value)
    return type(value)
end

'''

checks = r'''
local function check(fn, value, expected, label)
    local actual = fn(value)
    assert(actual == expected, string.format("%s(%q) = %s, expected %s", label, tostring(value), tostring(actual), tostring(expected)))
end

-- Folder paths may contain separators, but not traversal or absolute paths.
check(IsValidFolderPath, "MyScript", true, "IsValidFolderPath")
check(IsValidFolderPath, "MyScript/game", true, "IsValidFolderPath")
check(IsValidFolderPath, "../escape", false, "IsValidFolderPath")
check(IsValidFolderPath, "/absolute", false, "IsValidFolderPath")
check(IsValidFolderPath, "a/../../b", false, "IsValidFolderPath")
check(IsValidFolderPath, "", false, "IsValidFolderPath")

-- Config names are single path segments.
check(IsValidFileName, "default", true, "IsValidFileName")
check(IsValidFileName, "My Config 1", true, "IsValidFileName")
check(IsValidFileName, "../other/secret", false, "IsValidFileName")
check(IsValidFileName, "..", false, "IsValidFileName")
check(IsValidFileName, "sub/config", false, "IsValidFileName")
check(IsValidFileName, "sub\\config", false, "IsValidFileName")
check(IsValidFileName, ".", false, "IsValidFileName")
check(IsValidFileName, "   ", false, "IsValidFileName")

print("PASS: addon folder and file name validation")
'''

theme_checks = r'''
local function check(fn, value, expected, label)
    local actual = fn(value)
    assert(actual == expected, string.format("%s(%q) = %s, expected %s", label, tostring(value), tostring(actual), tostring(expected)))
end

check(IsValidThemeName, "Dark", true, "IsValidThemeName")
check(IsValidThemeName, "My Theme", true, "IsValidThemeName")
check(IsValidThemeName, "../escape", false, "IsValidThemeName")
check(IsValidThemeName, "nested/theme", false, "IsValidThemeName")
check(IsValidThemeName, "nested\\theme", false, "IsValidThemeName")
check(IsValidThemeName, "", false, "IsValidThemeName")
check(IsValidThemeName, "..", false, "IsValidThemeName")

print("PASS: theme name validation")
'''

with tempfile.TemporaryDirectory() as directory:
    directory = Path(directory)
    save_script = directory / "save_paths.luau"
    theme_script = directory / "theme_paths.luau"

    save_script.write_text(fixture + save_helpers + "\n" + checks)
    theme_script.write_text(fixture + theme_helpers + "\n" + theme_checks)

    interpreter = sys.argv[1] if len(sys.argv) > 1 else "luau"
    subprocess.run([interpreter, str(save_script)], check=True)
    subprocess.run([interpreter, str(theme_script)], check=True)
