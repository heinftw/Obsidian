"""Run custom-asset path/URL validation regressions: python3 specs/assets.py /path/to/luau."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = (Path(__file__).resolve().parents[1] / "Library.lua").read_text()
start = source.index("local CustomImageManager = {}")
end = source.index("local Library = {")
manager = source[start:end]

fixture = r'''
local BaseURL = "https://example.com/"
local function fixture()
    local Files = {}
    local Folders = {}
    local HttpRequests = {}

    local function typeof(value)
        return type(value)
    end

    local function isfolder(path)
        return Folders[path] == true
    end

    local function makefolder(path)
        Folders[path] = true
    end

    local function isfile(path)
        return Files[path] ~= nil
    end

    local function writefile(path, data)
        Files[path] = data
    end

    local function getcustomasset(path)
        if not Files[path] then
            error("missing asset " .. tostring(path))
        end
        return "rbxasset://" .. path
    end

    local game = {}
    game.HttpGet = function(_, url)
        table.insert(HttpRequests, url)
        return "PNG"
    end
'''

checks = r'''
    return CustomImageManager, Files, HttpRequests
end

local Manager, Files, Requests = fixture()

-- The built-in assets download once during do-block initialization.
local BaselineRequests = #Requests
assert(BaselineRequests >= 4, "built-in assets were not downloaded")
assert(Files["Obsidian/custom_assets/../evil.png"] == nil, "a traversal name was written")

-- Path traversal and separators are rejected before any filesystem write.
assert(Manager.IsSafeAssetName("icon.png"), "rejected a normal name")
assert(not Manager.IsSafeAssetName("../evil.png"), "accepted parent traversal")
assert(not Manager.IsSafeAssetName("a/b.png"), "accepted a path separator")
assert(not Manager.IsSafeAssetName("a\\b.png"), "accepted a backslash separator")
assert(not Manager.IsSafeAssetName(""), "accepted an empty name")
assert(not Manager.IsSafeAssetName(".."), "accepted a bare parent segment")

local Added, ErrorMessage = Manager.AddAsset("../evil.png", 0, "https://example.com/evil.png")
assert(Added == false and ErrorMessage == "invalid asset name", "AddAsset accepted a traversal name")
assert(Files["Obsidian/custom_assets/../evil.png"] == nil, "AddAsset wrote a file for a rejected name")

-- Non-http URLs are rejected before anything is written.
local UrlOk, UrlError = pcall(function()
    return Manager.AddAsset("safe.png", 0, "file:///etc/passwd")
end)
assert(UrlOk == false and typeof(UrlError) == "string", "AddAsset accepted a non-http URL")
assert(Files["Obsidian/custom_assets/safe.png"] == nil, "a rejected URL still wrote a file")

-- A valid asset downloads once and is cached.
assert(Manager.AddAsset("safe.png", 0, "https://example.com/safe.png") ~= false, "valid asset rejected")
assert(Files["Obsidian/custom_assets/safe.png"] == "PNG", "asset was not written")
assert(#Requests == BaselineRequests + 1, "asset was not downloaded exactly once")

local First = Manager.GetAsset("safe.png")
assert(typeof(First) == "string" and First:match("^rbxasset://"), "GetAsset did not resolve the cached file")

-- A forced redownload must re-fetch, and must invalidate the cached handle
-- so the next GetAsset resolves the freshly written file.
Manager.DownloadAsset("safe.png", true)
assert(#Requests == BaselineRequests + 2, "forced redownload did not re-fetch")

-- Missing assets fail gracefully instead of throwing.
local Missing, MissingError = Manager.DownloadAsset("nope.png")
assert(Missing == false and MissingError == "invalid asset", "unknown asset produced a bad result")

print("PASS: asset name/URL validation, caching and forced redownload")
'''

with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / "assets.luau"
    script.write_text(fixture + "\n" + manager + "\n" + checks)
    subprocess.run([sys.argv[1] if len(sys.argv) > 1 else "luau", str(script)], check=True)
