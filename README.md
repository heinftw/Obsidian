# Obsidian UI Library

A feature-complete UI library for Roblox scripts: tabs, groupboxes, dropdowns,
sliders, colour pickers, keybinds, notifications, dialogs, loading screens,
themes and saved configs.

**Documentation:** https://docs.mspaint.cc/obsidian

**Source code of the documentation site:**
https://github.com/mspaint-cc/docs.mspaint.cc/tree/main/src/content/obsidian

## Quick start

```lua
-- Pin a commit rather than a branch: `main` can change without review.
local repo = "https://raw.githubusercontent.com/deividcomsono/Obsidian/a5835067114abfef44020324803e359e672bc4c7/"
local Library = loadstring(game:HttpGet(repo .. "Library.lua"))()
local ThemeManager = loadstring(game:HttpGet(repo .. "addons/ThemeManager.lua"))()
local SaveManager = loadstring(game:HttpGet(repo .. "addons/SaveManager.lua"))()

local Window = Library:CreateWindow({
    Title = "My Script",
    Footer = "v1.0.0",
    ToggleKeybind = Enum.KeyCode.RightControl,
    Center = true,
    AutoShow = true,
})

local Tabs = {
    Main = Window:AddTab("Main", "home"),
    ["UI Settings"] = Window:AddTab("UI Settings", "settings"),
}

local Groupbox = Tabs.Main:AddLeftGroupbox("Features")
Groupbox:AddToggle("MyToggle", { Text = "Enabled", Default = true })
Groupbox:AddSlider("MySlider", { Text = "Speed", Default = 16, Min = 1, Max = 100, Rounding = 0 })

ThemeManager:SetLibrary(Library)
SaveManager:SetLibrary(Library)
ThemeManager:SetFolder("MyScript")
SaveManager:SetFolder("MyScript/game")
ThemeManager:ApplyToTab(Tabs["UI Settings"])
SaveManager:BuildConfigSection(Tabs["UI Settings"])
SaveManager:LoadAutoloadConfig()
```

`Example.lua` in this repository is a complete, commented example covering every
element type.

## Lifecycle

- `Library:CreateWindow(info)` builds the UI. Only one window per library
  instance is supported; create the window once and reuse it.
- `Library:Unload()` disconnects signals, runs `Library:OnUnload` callbacks,
  destroys the GUI and cancels background workers. It is safe to call twice.
- Loading a newer copy of `Library.lua` while an older one is still alive
  supersedes it: the old instance is unloaded first, and the new instance takes
  over `getgenv().Library`.

## Installation

### Raw GitHub

Download `Library.lua` and the `addons/` folder, or use the loader shown above.
Pinning a commit hash is recommended for published scripts.

### Wally

```toml
[dependencies]
Obsidian = "deividcomsono/obsidian@26.12.0"
```

`wally.toml` marks the package as `shared` because Wally has no client realm;
in practice every Obsidian API is client-only (it uses `LocalPlayer`, `CoreGui`
and executor functions such as `gethui`).

## Addons

| Addon | Purpose |
| --- | --- |
| `addons/SaveManager.lua` | Saves and loads element values as JSON configs, with autoload. |
| `addons/ThemeManager.lua` | Built-in themes, custom theme files, imports/exports and WCAG contrast warnings. |

Both addons expose `SetLibrary`, `SetFolder` and a builder that adds a groupbox
to one of your tabs. Always call `SetLibrary` before using them.

## What is not included

Obsidian is an executor-targeted library. It expects globals such as
`writefile`, `readfile`, `isfile`, `isfolder`, `listfiles`, `getcustomasset`
and `gethui`; missing file functions simply disable persistence instead of
erroring. It does not ship a server-side variant.

## Troubleshooting

- **UI does not appear:** check `Library.Unloaded`, `Library.ScreenGui.Parent`
  and call `Library:Toggle(true)`.
- **Remote icons missing:** the library logs a warning when the icon module
  cannot be fetched and falls back to text assets.
- **Configs not saving:** `writefile`/`makefolder` are unavailable in this
  executor, or the folder path fails validation.

## Development

- `Library.lua` is the library; `Library.d.luau` holds its exported types.
- `selene.toml` + `UNC.yml` configure linting, `.stylua.toml` formatting.
- `specs/` contains executable Luau regression scripts covering unload (including
  a script's own destroy-then-unload callback, handle/registry purging, tween
  cancellation, instance isolation, reload and post-unload connection/
  render-step leakage), GUI parenting, the guarantee
  that the library installs **no VM hooks and never wraps host-game code**,
  thread ownership, option validation, custom assets, addon path handling,
  atomic config/theme writes (including rollback when a write fails), the
  config/theme listings, the SaveManager ignore list, rich-text measurement and
  cursor restoration. Run the whole suite with
  `python3 specs/run.py path/to/luau` (any stock Luau CLI works; the specs mock
  Roblox instances, so no Roblox runtime is needed).
- `Example.lua` is the manual integration test; run it in an executor after
  changing the library.

## License

MIT. See `LICENSE`.
