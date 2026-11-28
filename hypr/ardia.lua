-- Ardia window rules for Omarchy's Hyprland Lua configuration.
-- Loaded from ~/.config/hypr/hyprland.lua via require("hypr.ardia").

if not o or not o.window then
  return
end

-- Main Ardia browser windows tile cleanly alongside Chromium-based browsers.
o.window("^ardia$", { tag = "+chromium-based-browser", tile = true })

-- Ardia utility windows float and center cleanly over the workspace.
o.window("^ardia-(little|settings|import)$", { float = true, center = true })

-- Uncomment to opt Ardia windows into Omarchy's standard window transparency:
-- o.transparent_window("^ardia$")
