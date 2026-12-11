"""Run atomic-save regressions: python3 specs/atomic.py /path/to/luau.

Runs the real staging/rollback block from SaveManager:Save and
ThemeManager:SaveCustomTheme against an in-memory filesystem, with the final
write made to fail either once (transient) or every time (persistent).
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]

TARGETS = {
    "addons/SaveManager.lua": ("    --// Write to a scratch file first", "function SaveManager:LoadJSON", "ConfigPath", "config"),
    "addons/ThemeManager.lua": ("    --// Stage the write under a temp name", "function ThemeManager:Delete", "ThemePath", "theme"),
}

fixture = r'''
local Files = {}
local FailuresLeft = 0
local TargetPath = "@PATH@"

local function typeof(value)
    return type(value)
end

local function isfile(path)
    return Files[path] ~= nil
end

local function readfile(path)
    if Files[path] == nil then
        error("no such file: " .. tostring(path))
    end
    return Files[path]
end

--// A failing write models a truncated/partial write: the file keeps the
--// bytes written before the executor ran out of space, then errors.
local function writefile(path, data)
    if FailuresLeft ~= 0 and path == TargetPath then
        if FailuresLeft > 0 then
            FailuresLeft -= 1
        end

        Files[path] = string.sub(data, 1, math.floor(#data / 2))
        error("disk full")
    end

    Files[path] = data
end

local function RemoveFile(path)
    Files[path] = nil
end

local delfile = RemoveFile

local function Save(Path, EncodedData)
'''

checks = r'''

local Original = "{\"old\":true}"
Files[TargetPath] = Original

--// Transient failure: the final write dies once, the rollback succeeds, so
--// the previous contents are byte-identical and no staging files remain.
FailuresLeft = 1
local Ok, Err = Save(TargetPath, "{\"new\":true}")
assert(Ok == false, "save reported success while the final write failed")
assert(typeof(Err) == "string" and Err ~= "", "failed save returned no reason")
assert(Files[TargetPath] == Original, "previous contents were not restored")
assert(Files[TargetPath .. ".tmp"] == nil, "temp file leaked after failure")
assert(Files[TargetPath .. ".bak"] == nil, "backup leaked after a successful rollback")

--// Persistent failure: the file cannot be rewritten, so the backup must be
--// kept and the error must point at it, otherwise the data is unrecoverable.
FailuresLeft = -1
local Ok2, Err2 = Save(TargetPath, "{\"newer\":true}")
assert(Ok2 == false, "save reported success while every write failed")
assert(typeof(Err2) == "string" and string.find(Err2, "%.bak", 1, false) ~= nil, "error does not name the backup")
assert(Files[TargetPath .. ".tmp"] == nil, "temp file leaked after persistent failure")
assert(Files[TargetPath .. ".bak"] == Original, "backup does not hold the previous contents")

--// Recovery: once writes work again the next save replaces everything and
--// clears the staging files left behind by the failed attempt.
FailuresLeft = 0
local Ok3 = Save(TargetPath, "{\"new\":true}")
assert(Ok3 == true, "valid save failed")
assert(Files[TargetPath] == "{\"new\":true}", "file was not replaced")
assert(Files[TargetPath .. ".tmp"] == nil and Files[TargetPath .. ".bak"] == nil, "staging files leaked")

--// Executors may not expose delfile at all; saving must still work.
delfile = nil
local Ok4 = Save(TargetPath, "{\"no-delfile\":true}")
assert(Ok4 == true, "save failed when delfile was unavailable")
assert(Files[TargetPath] == "{\"no-delfile\":true}", "file was not written without delfile")
delfile = RemoveFile

--// Saving a brand new file works too.
local FreshPath = "settings/fresh.json"
local Ok5 = Save(FreshPath, "{}")
assert(Ok5 == true and Files[FreshPath] == "{}", "new file was not written")

print("PASS: atomic save, rollback, backup retention and cleanup")
'''

failures = []
with tempfile.TemporaryDirectory() as directory:
    for index, (path, (begin_marker, end_marker, variable, noun)) in enumerate(TARGETS.items()):
        source = (root / path).read_text()
        block = source[source.index(begin_marker) : source.index(end_marker)]
        block = block.replace(variable, "Path")
        block = block.replace("function SaveManager:Save(", "local function Save(")
        block = block.replace("function ThemeManager:SaveCustomTheme(", "local function Save(")

        fixture_text = fixture.replace("@PATH@", "settings/config.json")
        script_text = fixture_text + block + "\n" + checks
        script_path = Path(directory) / f"atomic{index}.luau"
        script_path.write_text(script_text)

        result = subprocess.run(
            [sys.argv[1] if len(sys.argv) > 1 else "luau", str(script_path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip().splitlines()
            failures.append(f"{path}: {detail[0] if detail else 'unknown failure'}")

if failures:
    print("FAIL: atomic-save regressions")
    for failure in failures:
        print("  " + failure)
    sys.exit(1)

print("PASS: atomic save, rollback, backup retention and cleanup (config + theme)")
