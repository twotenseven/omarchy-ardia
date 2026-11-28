#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== Syntax checking shell scripts ==="
bash -n \
  "$REPO_ROOT/install.sh" \
  "$REPO_ROOT/uninstall.sh" \
  "$REPO_ROOT/bin/omarchy-ardia" \
  "$REPO_ROOT/hooks/theme-set.d/ardia" \
  "$REPO_ROOT/hooks/font-set.d/ardia" \
  "$REPO_ROOT/tests/test_install.sh"

TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

export HOME="$TMP_ROOT/home"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_DATA_HOME="$HOME/.local/share"
export XDG_STATE_HOME="$HOME/.local/state"
export XDG_BIN_HOME="$HOME/.local/bin"
export XDG_RUNTIME_DIR="$TMP_ROOT/runtime"
export ARDIA_DATA_DIR="$XDG_CONFIG_HOME/ardia"
export PATH="$XDG_BIN_HOME:$TMP_ROOT/mockbin:$PATH"

mkdir -p \
  "$HOME" \
  "$XDG_CONFIG_HOME/hypr" \
  "$XDG_STATE_HOME/omarchy/current/theme" \
  "$ARDIA_DATA_DIR/config" \
  "$XDG_DATA_HOME/applications" \
  "$TMP_ROOT/mockbin"

# Mock ardia binary and desktop entry
cat >"$TMP_ROOT/mockbin/ardia" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
chmod +x "$TMP_ROOT/mockbin/ardia"

cat >"$XDG_DATA_HOME/applications/ardia.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Ardia
Exec=ardia %U
Icon=ardia
StartupWMClass=ardia
EOF

# Mock hyprland.lua with existing user lines
cat >"$XDG_CONFIG_HOME/hypr/hyprland.lua" <<'EOF'
-- User Hyprland config
require("default.hypr.omarchy")
o.window("kitty", { opacity = "0.95" })
EOF

# Existing Ardia config.json with user settings that must be preserved
cat >"$ARDIA_DATA_DIR/config/config.json" <<'EOF'
{
  "$schema": "./config.schema.json",
  "theme": "nord",
  "settings": {
    "tabLayout": "top",
    "compactToolbar": true
  }
}
EOF

# Active Omarchy theme (Tokyo Night)
cat >"$XDG_STATE_HOME/omarchy/current/theme/colors.toml" <<'EOF'
mode = "dark"
accent = "#7aa2f7"
selection = "#292e42"
muted = "#414868"
background = "#1a1b26"
dark_background = "#13141c"
darker_background = "#0e0e14"
lighter_background = "#24283b"
foreground = "#a9b1d6"
dark_foreground = "#565f89"
light_foreground = "#b4bee6"
bright_foreground = "#c0caf5"
red = "#f7768e"
yellow = "#e0af68"
green = "#9ece6a"
EOF
printf 'tokyo-night\n' >"$XDG_STATE_HOME/omarchy/current/theme.name"

echo "=== Running install.sh ==="
"$REPO_ROOT/install.sh"

# Verify installed files & symlinks
[[ -L "$XDG_BIN_HOME/omarchy-ardia" ]]
[[ -L "$XDG_BIN_HOME/omarchy-ardia-sync" ]]
[[ -L "$XDG_CONFIG_HOME/omarchy/themed/ardia.json.tpl" ]]
[[ -x "$XDG_CONFIG_HOME/omarchy/hooks/theme-set.d/ardia" ]]
[[ -x "$XDG_CONFIG_HOME/omarchy/hooks/font-set.d/ardia" ]]
[[ -L "$XDG_CONFIG_HOME/omarchy/icons/papercraft/ardia.svg.tpl" ]]
[[ -L "$XDG_CONFIG_HOME/omarchy/icons/arcade/ardia.svg.tpl" ]]
[[ -L "$XDG_CONFIG_HOME/hypr/ardia.lua" ]]
[[ -f "$XDG_CONFIG_HOME/omarchy/ardia.conf" ]]
grep -q 'require("hypr\.ardia")' "$XDG_CONFIG_HOME/hypr/hyprland.lua"

# Idempotent second install should not duplicate hyprland.lua include
"$REPO_ROOT/install.sh"
include_count="$(grep -c 'require("hypr\.ardia")' "$XDG_CONFIG_HOME/hypr/hyprland.lua")"
[[ "$include_count" -eq 1 ]]

# Verify initial sync results and preserved settings
python3 - "$ARDIA_DATA_DIR/config/config.json" "$ARDIA_DATA_DIR/config/themes/omarchy.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
th = json.load(open(sys.argv[2]))
assert cfg["theme"] == "omarchy", cfg
assert cfg["settings"]["tabLayout"] == "top", cfg
assert cfg["settings"]["compactToolbar"] is True, cfg
assert cfg["settings"]["appearance"] == "dark", cfg
assert th["dark"]["panel"] == "#1a1b26", th["dark"]["panel"]
assert th["dark"]["accent"] == "#7aa2f7", th["dark"]["accent"]
PY

echo "=== Simulating theme-set and font-set hooks ==="
cat >"$XDG_STATE_HOME/omarchy/current/theme/colors.toml" <<'EOF'
mode = "light"
accent = "#1e66f5"
selection = "#ccd0da"
muted = "#acb0be"
background = "#eff1f5"
dark_background = "#e3e4e8"
darker_background = "#d7d8dc"
lighter_background = "#dce0e8"
foreground = "#4c4f69"
dark_foreground = "#9ca0b0"
light_foreground = "#5c5f77"
bright_foreground = "#4c4f69"
red = "#d20f39"
yellow = "#df8e1d"
green = "#40a02b"
EOF
printf 'catppuccin-latte\n' >"$XDG_STATE_HOME/omarchy/current/theme.name"

bash "$XDG_CONFIG_HOME/omarchy/hooks/theme-set.d/ardia" "catppuccin-latte"
bash "$XDG_CONFIG_HOME/omarchy/hooks/font-set.d/ardia" "JetBrainsMono Nerd Font"

python3 - "$ARDIA_DATA_DIR/config/config.json" "$ARDIA_DATA_DIR/config/themes/omarchy.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
th = json.load(open(sys.argv[2]))
assert cfg["settings"]["appearance"] == "light", cfg
assert th["light"]["panel"] == "#eff1f5", th["light"]["panel"]
assert th["light"]["accent"] == "#1e66f5", th["light"]["accent"]
PY

echo "=== Running CLI status & check ==="
"$XDG_BIN_HOME/omarchy-ardia" status | grep -q 'catppuccin-latte (light)'
"$XDG_BIN_HOME/omarchy-ardia" check | grep -q 'OK:'

echo "=== Running uninstall.sh ==="
"$REPO_ROOT/uninstall.sh"

[[ ! -e "$XDG_BIN_HOME/omarchy-ardia" ]]
[[ ! -e "$XDG_BIN_HOME/omarchy-ardia-sync" ]]
[[ ! -e "$XDG_CONFIG_HOME/omarchy/themed/ardia.json.tpl" ]]
[[ ! -e "$XDG_CONFIG_HOME/omarchy/hooks/theme-set.d/ardia" ]]
[[ ! -e "$XDG_CONFIG_HOME/omarchy/hooks/font-set.d/ardia" ]]
[[ ! -e "$XDG_CONFIG_HOME/omarchy/icons/papercraft/ardia.svg.tpl" ]]
[[ ! -e "$XDG_CONFIG_HOME/omarchy/icons/arcade/ardia.svg.tpl" ]]
[[ ! -e "$XDG_CONFIG_HOME/hypr/ardia.lua" ]]
[[ ! -e "$ARDIA_DATA_DIR/config/themes/omarchy.json" ]]

! grep -q 'omarchy-ardia' "$XDG_CONFIG_HOME/hypr/hyprland.lua"
grep -q 'o.window("kitty", { opacity = "0.95" })' "$XDG_CONFIG_HOME/hypr/hyprland.lua"

python3 - "$ARDIA_DATA_DIR/config/config.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
assert cfg["theme"] is None, cfg
assert cfg["settings"]["tabLayout"] == "top", cfg
assert cfg["settings"]["compactToolbar"] is True, cfg
PY

echo "=== Testing --copy install & uninstall ==="
"$REPO_ROOT/install.sh" --copy --no-hypr --no-icons
[[ -f "$XDG_BIN_HOME/omarchy-ardia" && ! -L "$XDG_BIN_HOME/omarchy-ardia" ]]
[[ ! -e "$XDG_CONFIG_HOME/hypr/ardia.lua" ]]
"$REPO_ROOT/uninstall.sh"
[[ ! -e "$XDG_BIN_HOME/omarchy-ardia" ]]

echo "ALL INSTALL LIFECYCLE TESTS PASSED"
