## 10.12.2026

```diff
[fixed]
+ Unload takes the GUI off screen before running any callback, so a throwing
  connection, element Destroy or user unload handler can no longer abort
  teardown and leave a visible-but-dead window ("I pressed unload and the UI
  froze, cannot drag or anything"). Signal disconnects are individually pcall'd
+ The cursor render step checks the exit condition before touching the Cursor;
  a throw there used to skip its own unbind and leave it re-forcing the mouse
  icon every frame for the rest of the session. It is also unbound explicitly
  from Unload now
+ Window:Toggle is inert after unload; ActiveLoading.Destroy called it mid
  teardown and revived a destroyed window
+ Tooltip measurement is nil-safe; its AbsolutePosition listener outlives
  Unload and used to error on every mouse move
+ MakeResizable registered its input connections twice
+ The library no longer hooks the Luau VM. Loading used to call hookfunction on
  Instance.new, coroutine.create/resume/wrap and task.spawn/defer/delay, plus
  hookmetamethod on the shared RBXScriptSignal.__index, so every instance,
  thread and signal connection in the entire client ran through this module.
  On games with per-frame particle systems that overhead stalled or crashed the
  client; a stale tracker left by an older version is now undone on load
+ Instance and thread ownership is tracked explicitly and locally (Own,
  TrackThread), so Unload still cancels its own workers and destroys its own
  instances without any global state
+ MakeResizable's input connections are now registered for cleanup; previously
  they were never disconnected on unload
+ CreateWindow's Studio viewport retry loop is bounded and tolerates a nil
  CurrentCamera; it used to spin forever if the viewport never grew
+ The render-step cursor binding name is unique per instance; it was derived
  from tostring({}) and a garbage-collected address collision could unbind
  another script's render step
+ GetTextBounds and tooltip measurement tolerate a nil CurrentCamera (respawns,
  teleports) instead of error-spamming every frame, and destroy their
  GetTextBoundsParams instead of leaking one per measurement
+ Unload no longer cancels the caller's loader thread
+ Unload preserves the global Library reference if a replacement was loaded during cleanup
+ Shared hidden-UI parent containers are no longer treated as script-owned instances during cleanup
+ GUI parenting falls back to CoreGui when gethui returns a detached cached container
+ Unload now actually destroys dictionary-keyed tabs and disconnects tooltip signals
+ Unload releases Window/ActiveTab/ActiveLoading handles and resets option tables
+ Unload purges every live handle (ScreenGui/Window/LocalPlayer/Cursor) and empties every registry
+ Unload replaces all methods with inert stubs so a retained Library cannot reach the destroyed GUI
+ Unload cancels every tween it created, including the forever-repeating spinners
+ Each instance owns its tracking tables, so unloading one can never disturb another
+ Unload stops notification timer threads and key-picker waits that used to poll after the GUI was gone
+ GiveSignal disconnects instead of accumulating once the library is unloaded
+ Unload restores the system cursor and releases the ThemeManager addon global
+ The in-game cursor is no longer left hidden after closing the menu; the original
  state is captured once and only restored by the instance that overrode it
+ Library:Validate no longer returns (and lets callers mutate) shared templates
+ Library:CreateWindow rejects a second window and use after Unload
+ Notify treats missing Title/Description as nil instead of the string "nil"
+ Text measurement no longer throws "Error parsing rich text" on tooltips/labels
  containing "<", ">" or a bare "&"; it retries as plain text and never breaks a hover
+ Forced asset re-downloads invalidate the cached getcustomasset handle
+ SetDPIScale, SetCornerRadius, SetTotalSteps, ChangeStep and SetNotifySide validate input
+ SaveManager/ThemeManager reject path traversal in folder, config and theme names
+ SaveManager:ClearIgnoreIndexes removes specific indexes from the ignore list
+ SaveManager/ThemeManager write configs/themes atomically instead of truncating on failure
+ A failed final write rolls back to the previous contents, or keeps a .bak copy if even that fails
+ Config/theme lists and deletes skip the .tmp/.bak staging files atomic writes create
+ SetIgnoreIndexes adds to the ignore list instead of replacing it, so IgnoreThemeSettings()
  followed by SetIgnoreIndexes({...}) no longer drops the theme ignores
+ SaveManager:LoadJSON reports per-element failures instead of deferring them silently
+ ThemeManager surfaces load/save/default failures instead of always reporting success
+ ThemeManager applies an empty BackgroundImage (clears the image) instead of ignoring it
+ SetBackgroundImage accepts an empty value to clear the background
+ WaitForEvent cancels its timeout task and cannot double-fire
+ Only threads the library starts are cancelled; threads waiting on signals are left alone

[changes]
+ Asset and icon-module URLs are pinned to a reviewed revision
+ SaveManager no longer creates folders as a side effect of being required
+ Example loader checks HttpGet/loadstring results and is pinned to a commit
+ init.luau uses @self requires and no longer exports a nil Types value
+ Library.d.luau declares the implemented methods and drops phantom ones
+ UNC.yml and .vscode/globals.d.luau declare hookfunction/hookmetamethod/loadstring/files APIs
+ tests are no longer gitignored; specs/ ships an executable regression suite (fifteen specs)
+ README documents quick start, lifecycle, addons, troubleshooting and development
```

## 28.09.2026

```diff
[features]
+ Icon, SetIcon for Buttons and SubButtons
+ AddTabbox for Tabbox tabs (SubTab:AddTabbox)

[changes]
+ Tabbox tabs now have Type "SubTab"
+ Tabbox.ParentBox can now be a Groupbox or a SubTab
+ Button and SubButton text moved from Base to a new Label (TextLabel), Base.Text is now empty

[fixed]
+ Fixed window footer growing thicker with CornerRadius
+ Fixed tab buttons scrollbar being visible on higher DPI scales
```

## 20.09.2026

```diff
[features]
+ KeepDisabledValuePosition for Dropdown (keeps DisabledValues in their Values order instead of moving them to the end)
+ SetMaxPopOutHeight(MaxHeight: number) for popout groupboxes and tabboxes
+ SetPopOutWidth(Width: number) for popout groupboxes and tabboxes
+ KeyPicker:SetMenuVisibility(Visible: boolean)

[fixed]
+ Fixed text and UI elements sizing incorrectly at different DPI scales or screen resolutions
+ Fixed dropdown arrows overlapping the footer when scrolling
```

## 04.09.2026

```diff
[features]
+ TabButtonsStyle for CreateWindow (Gap, Padding, CornerRadius, Indicator, IndicatorWidth, IndicatorHeight)
+ Library.Cursor:ChangeCrossColor(Color)
+ Library.Cursor:ResetCross()
+ Library.Cursor:ChangeIcon(ImageId)
+ Library.Cursor:ChangeIconColor(Color)
+ Library.Cursor:ChangeIconSize(Size)
+ Library.Cursor:ResetIcon()
+ Library.Cursor:ResetCursor()

[changes]
+ Library:ChangeCursorCrossColor, ResetCursorCross, ChangeCursorIcon, ChangeCursorIconColor, ChangeCursorIconSize and ResetCursorIcon are deprecated; use Library.Cursor instead

[fixed]
+ Fixed KeyPickers not updating visually when toggled from the keybind menu
```

## 31.08.2026

```diff
[features]
+ Tooltip support for tab buttons

[changes]
+ ColorPickers use the smallest possible size on Mobile now
+ SetValue will now set the Value but will not run the Callbacks when the element is disabled
+ Search now switches to the tab with the most prominent match

[fixed]
+ Fixed notifications resizing incorrectly
+ Fixed Toggle and Lock buttons on mobile impossible to click
+ Fixed KeyPickers and ColorPickers still able to be changed while disabled in the UI
+ Fixed KeyPickers and ColorPickers not updating visually if they are disabled or not
```

## 25.08.2026

```diff
[features]
+ Library:ApplyLucideIcon(ImageGui: ImageLabel | ImageButton, Icon: LucideIcon, Rotation: number?)
+ Groupbox/Tabbox pop-out into draggable element (enabled by default)
+ Tabbox and Groupbox :SetPoppedOut, :TogglePoppedOut
+ Fuzzy matching for sidebar and dropdown search
+ Window snapping to screen edges/center (Snapping, SnapAvoidCoreGui, SnapDistance, SnapMargin)
+ Window:SetSnapping(Enabled, Distance?, Margin?)
+ Automatic WCAG contrast checking for themes

[changes]
+ Dropdown search results are sorted by best match
+ Matching a Tab/Groupbox name in search reveals all of its contents
+ ZIndex changed to Siblings mode
+ Increased the maximum width for Button KeyPickers
+ Escape dismisses open menus/dialogs and releases text input focus (without toggling the window)
+ AccentColor focus-border tween applied to all text inputs
+ Hover feedback on KeyBox Execute and KeyPicker key display buttons

[fixes]
+ Fixed Tab:SetOrder()
+ Fixed Dropdown:SetValueImages()
+ Fixed KeyPicker sliding animation sometimes causing errors
+ Fixed Button KeyPickers not resizing properly to fit the text
+ Fixed mouse icon state not reverting properly
+ Fixed corner radiuses not properly changing with Dropdowns, KeyPickers, ColorPickers and certain Context Menus
```

## 23.08.2026

```diff
[features]
+ Import/Export Theme and Configuration JSON through the UI
```

## 20.08.2026

```diff
[features]
+ Groupbox Descriptions, Groupbox:SetDescription()

[changes]
+ :AddLeftGroupbox(...) and :AddRightGroupbox(...) are now deprecated; use :AddGroupbox({ ... }) instead
```

## 17.08.2026

```diff
[features]
+ ColorPicker.Resizable
+ Window.AlwaysOnTop, Window:SetAlwaysOnTop, Loading.AlwaysOnTop

[changes]
+ TextBox focus now tweens the border between OutlineColor and AccentColor
+ Added Hover highlights on Dropdown items, KeyPicker mode-select buttons, and ColorPicker context menu items

[fixes]
+ Implemented MinContainerWidth properly
```

## 12.08.2026

```diff
[features]
+ Large dropdown lists are now virtualized for faster opens and lower instance count
+ Dropdowns no longer crash the game with over 10,000 values
+ Dictionary Values support: key = selection identity, value = display label
+ Dropdown:SetValues now prunes stale selections that are no longer in Values

[changes]
+ Dropdown.DisabledValues and Dropdown.ValueImages now accept dictionary keys or labels
+ Dropdown:AddValues on dictionary Values merges maps (or key=label for arrays)
+ Sparse numeric tables are treated as arrays (value identity), not dictionaries

[fixes]
+ Multi-dropdown dictionary keys no longer stripped to display labels (Issue #109)
```

## 11.07.2026

```diff
[changes]
+ Loading configs now triggers element callbacks even if their value hasn't changed
```

## 09.07.2026

```diff
[changes]
+ Background Image now supports external URLs using getcustomasset
```

## 07.07.2026

```diff
[features]
+ Dropdown.DragSelect, Dropdown:SetDragSelect(Value: boolean) (only works on non-touch devices and Multi dropdowns)
+ Animations.Groupbox, Animations.KeyPicker

[changes]
+ Notification appear and disappear animations are now smooth

[fixes]
+ Fixed Library.ToggleKeybind
```

## 05.07.2026

```diff
[features]
+ Added Animations.ToggleWindow
+ Added Animations.TabSwitch, TabTransitionTime, TabSwipeOffset, TabSwipeFrom (left/right/top/bottom)
+ Added Animations.Dropdown
+ Window:SetAnimations(Animations, TabTransitionTime, TabSwipeOffset, TabSwipeFrom)
+ Added DisableCollapsing to AddLeftGroupbox, AddRightGroupbox

[changes]
+ KeyPickers now allow setting the bind to any modifier key if it was only pressed and not held down

[fixes]
+ Fixed Library.ToggleKeybind not working properly with modifier keys
+ Fixed KeyPickers firing while picking a bind for any KeyPicker
```

## 02.07.2026

```diff
[changes]
+ Save Manager and Theme Manager refactored
+ Save Manager now saves the keybind menu visibility and position
+ Save Manager and Theme Manager now show what theme is the default and what config is autoloaded inside the dropdowns

[fixes]
+ Fixed dialogs buttons breaking with Destructive buttons if ThemeManager:SetDefaultTheme was used
```

## 01.07.2026

```diff
[features]
+ Confirmation dialogs to destructive actions in Save Manager and Theme Manager
+ Groupbox collapsed state now saves in configuration files
```


## 28.06.2026

```diff
[features]
+ Groupbox:SetVisible(Visible: boolean), Groupbox:Show(), Groupbox:Hide()
+ Groupbox:AddTabbox()
+ Collapse Groupbox arrow (disable with DisableCollapsing option)
+ TitleColor, DescriptionColor options for Library:Notify({ ... })
+ Library.Scheme.BackgroundImage and "Background Image" option in Theme Manager
+ Library.Window

[changes]
+ Tabbox:AddTab() now returns Tab and TabStoringIndex
+ Window BackgroundImage can now be set even when it was previously not set during creation

[fixes]
+ Fixed searching restoring hidden elements each time
+ Fixed attempt to index nil with 'Destroy' errors in Dropdown:BuildDropdownList()
+ Fixed rounded corners with Tab buttons inside Tabbox
+ Fixed Tab button spacing when it doesn't have name
```

## 26.06.2026

```diff
[features]
+ :Destroy() function for every element
+ Volume option for Library:Notify()
+ KeyPicker for buttons (Only works with 'Press' mode, Callback to the button will have an passed value FromKeyPicker which will be true if it was activated by the key picker)
+ Icon and IconPosition parameters to Library:AddDraggableLabel() and Library:AddDraggableButton()
+ Slider.AllowRightClickInput (right click/double tap to open text input for specific value)
+ Library:AddDraggableImageButton()

[changes]
+ Implemented individual rounded corners for certain elements (dropdowns, right-click context menus)
+ Right-click context menus will now connect to the buttons visually
+ Dropdown:GetActiveValues() => Dropdown:GetActiveValues(ReturnCountForMulti: boolean) [true => returns value count]
+ The dropdown menu will now close if the button is not visible on the screen.
+ Other KeyPickers will no longer trigger when you are selecting the keybind
+ Mouse button KeyPickers will no longer trigger when you have the UI opened
+ Draggable labels, buttons, menus and image buttons will now find an position where they won't overlap other dragging elements

[fixes]
+ Fixed AllowNull not properly working with Multi dropdowns
+ Fixed dropdown context menu not matching button size on the X axis

[optimizations]
+ Obsidian Library table will now get properly garbage collected after calling Library:Unload()
```

## 21.04.2026

```diff
[features]
+ SaveManager:SetLoadingOrder(enabled: boolean, order: { })
```

## 05.04.2026

```diff
[features]
+ Library.Scheme.DestructiveColor
+ Library:CreateLoading(LoadingInfo)
~ Read documentation at http://docs.mspaint.cc/obsidian/core/library/loading
```

## 03.04.2026

```diff
[features]
+ Tab:SetVisible()
```

## 28.03.2026

```diff
[features]
+ Dropdown.FormatListValue(Value)
  - Randomized formatting will not be preserved as the function is called every time the context menu is rebuilt
```

## 24.03.2026

```diff
[features]
+ Input.VerifyValue(NewValue: string): boolean
+ Input.ClearTextOnBlur
+ KeyPicker.Blacklisted, KeyPicker.BlacklistedModifiers
+ KeyPicker.Whitelisted, KeyPicker.WhitelistedModifiers

[changes]
+ CornerRadius now applies to more elements
+ Height of the slider increased by 1px
```

## 17.03.2026

```diff
[features]
+ Window:SetCornerRadius(Radius: number)

[fixes]
+ Fixed Window:SetFooter not changing the label text
+ Fixed footer background not properly resizing
+ Fixed Tab buttons not respecting corner radius
```

## 16.01.2026

```diff
[features]
+ Library:ResetCursorIcon()
+ Library:ChangeCursorIcon(ImageId: string)
+ Library:ChangeCursorIconSize(Size: UDim2)
```

## 30.12.2025

```diff
[breaking changes]
! Library.Scheme:
  .Red -> .RedColor
  .Dark -> .DarkColor
  .White -> .WhiteColor
! WindowInfo.Compact -> WindowInfo.SidebarCompacted
! WindowInfo.SidebarMinWidth -> WindowInfo.MinSidebarWidth
! WindowInfo.MinContentWidth -> WindowInfo.MinContainerWidth
- WindowInfo.SidebarCollapseThreshold
- WindowInfo.SidebarHighlightCallback function
- WindowInfo.InitialSidebarWidth
- WindowInfo.InitialSidebarScale

[fixes]
+ Fixed DPI Scaling

[features]
+ WindowInfo.DisableCompactingSnap
  -> WindowInfo.CompactWidthActivation

[changes]
+ WindowInfo.SidebarCompactWidth default value (54) to new value (48)
+ Library:SetWatermark is deprecated due to Library:AddDraggableLabel having the same functionality
```

## 18.12.2025

```diff
+ Patched static key bypass inside Key Box
    * The AddKeyBox function now only takes the callback function
    * The callback function only returns the provided key, you need to implement your own handler inside the callback
```

## 09.11.2025

```diff
+ Added Library.ImageManager (https://docs.mspaint.cc/obsidian/core/library/utility#custom-asset-icons)
```

## 02.11.2025

```diff
+ Warning Box now follows the UI style of Obsidian (rounded corners with outlines)
+ Watermark now correctly resizes itself with new line characters
```

## 01.11.2025

```diff
+ The ignored indexes (SaveManager.SetIgnoreIndexes) are no longer applied when you load a configuration that contains them
```

## 5.10.2025

```diff
+ Added support for modifier keys in KeyPicker (for example: LCtrl + E)
+ Fixed DoClick not calling the correct callbacks
```

## 17.09.2025

```diff
+ Added support for custom icons (rbxasset, rbxassetid, rbxthumb, getcustomasset) for Tabs and Groupboxes
```

## 14.09.2025

```diff
+ Added `Press` mode to `KeyPicker`
```

## 19.08.2025

```diff
+ Fixed `KeyPicker` in Toggle mode not working properly when Key is nil
```

### 12.08.2025

```diff
+ Fixed `Tab:UpdateWarningBox()` not resizing properly
```

### 10.08.2025

```diff
+ Added a LockSize option `Tab:UpdateWarningBox()` to set the maximum size of the warning box to 3.25 size of the Tab Container (optional)
+ Added support for mouse button 3 (middle click)
```

### 17.07.2025

```diff
+ Added Description parameter to `Window:AddTab()` method to set a description for the tab
+ Updated `Window:AddTab()` method to accept a table with Name, Icon, and Description or a table with Name, Icon (optional), and Description (optional)
+ Updated `Library:CreateWindow()`'s WindowInfo parameter to include a `DisableSearch` option to disable the search box in the window
```

### 15.07.2025

```diff
+ Added watermark support to the library
+ Added `Library:SetWatermarkVisibility()` method to toggle the visibility of the watermark
+ Added `Library:SetWatermark()` method to set the watermark text
```

### 14.07.2025

```diff
+ Added `AddImage` component
```

### 13.07.2025

```diff
+ Updated lucide icons to the latest version
+ Changed lucide icons to be using `getcustomasset` to bypass ContentProvider detections
+ Added `AddViewport` component
```

### 12.07.2025

```diff
+ Added `ThemeManager:SetDefaultTheme()` method to set the default theme for the library
+ Improved `Library:SafeCallback()` to handle errors correctly and return everything correctly (previously it would only return the first return value)
+ Added `BackgroundImage` parameter to `Window` constructor to set a background image for the window
```

### 02.07.2025

```diff
+ Added dropdown support for `AddDependencyBox` and `AddDependencyGroupBox`
```

### 15.06.2025

```diff
+ Fixed Obsidian's `Library:Validate()` function to ignore arrays (setting modes option on AddKeyPicker would fail previously)
```

### 04.06.2025

```diff
+ Added Notify.Persist and Notify:Destroy() methods to make persistent notifications easier to manage
+ Added Icon parameter to Groupbox constructor that matches the accent color.
```

### 17.05.2025

```diff
+ Added a new `AddDependencyBox` and `AddDependencyGroupBox` methods to the `Groupbox` class
```

### 18.01.2024

```diff
+ Added a Hover Animation to Buttons
+ Added Risky to Buttons
+ Changed Toggle's Checkbox to Switch (Checkbox is still possible with AddCheckbox)
+ Dropdown disabled values moved to the bottom
+ Fixed DPI Scale issues (Title Wrapping, Slider Fill Bar and Dropdown Menu Size)
```
