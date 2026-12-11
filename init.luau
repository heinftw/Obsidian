-- Rojo directory module. Relative requires inside an init.luau resolve
-- against the module itself, so children are addressed with @self.
local Types = require("@self/Library.d")
local LibraryModule = require("@self/Library")

return {
    Library = (LibraryModule :: any) :: Types.Library,
    -- Library.d.luau is a type-only module: its runtime value is nil, so it is
    -- intentionally not re-exported as `Types`.
    SaveManager = require("@self/addons/SaveManager"),
    ThemeManager = require("@self/addons/ThemeManager"),
}
