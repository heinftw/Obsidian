"""Run config/theme listing regressions: python3 specs/listing.py /path/to/luau.

Extracts the real file-name loops from SaveManager:RefreshConfigList and
ThemeManager:ReloadCustomThemes and checks that atomic-write staging files
(".tmp"/".bak") never appear as user-visible configs or themes.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]


def extract_loop(path: str) -> str:
    source = (root / path).read_text()
    start = source.index("    local FileNames = {}")
    start = source.index("    for _, FilePath in Files do", start)
    end = source.index("\n    end\n", start) + len("\n    end\n")
    return source[start:end]


CASES = {
    "addons/SaveManager.lua": ("autoload", '{"main", "pvp"}'),
    "addons/ThemeManager.lua": ("default", '{"midnight", "solar"}'),
}

failures = []
with tempfile.TemporaryDirectory() as directory:
    for index, (path, (reserved, expected)) in enumerate(CASES.items()):
        loop = extract_loop(path)
        script = f'''
local Files = {{
    "/settings/{reserved}.json",
    "/settings/alpha.json",
    "/settings/alpha.json.tmp",
    "/settings/alpha.json.bak",
    "/settings/beta.json",
    "/settings/beta.json.tmp",
    "C:\\\\settings\\\\gamma.json",
    "C:\\\\settings\\\\gamma.json.bak",
    "/settings/notes.txt",
    "/settings/no_extension",
}}

local FileNames = {{}}
{loop}
table.sort(FileNames)

local Joined = table.concat(FileNames, ",")
local Expected = "alpha,beta,gamma,notes"

assert(Joined == Expected, "unexpected listing: " .. Joined)
assert(not Joined:find("%.tmp") and not Joined:find("%.bak"), "staging file listed: " .. Joined)
print("ok {path}")
'''
        script_path = Path(directory) / f"listing{index}.luau"
        script_path.write_text(script)
        result = subprocess.run(
            [sys.argv[1] if len(sys.argv) > 1 else "luau", str(script_path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            failures.append(f"{path}: {(result.stderr or result.stdout).strip().splitlines()[0]}")

if failures:
    print("FAIL: listing regressions")
    for failure in failures:
        print("  " + failure)
    sys.exit(1)

print("PASS: staging files hidden from config and theme lists")
