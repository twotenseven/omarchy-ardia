#!/usr/bin/env bash
set -euo pipefail

resolve_self_dir() {
  local src="${BASH_SOURCE[0]}"
  local dir target
  while [[ -L "$src" ]]; do
    dir="$(cd -- "$(dirname -- "$src")" && pwd)"
    target="$(readlink "$src")"
    [[ "$target" == /* ]] && src="$target" || src="$dir/$target"
  done
  cd -- "$(dirname -- "$src")" && pwd
}

REPO_DIR="$(resolve_self_dir)"
XDG_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
XDG_STATE="${XDG_STATE_HOME:-$HOME/.local/state}"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"

COPY_MODE=0
WITH_HYPR=1
WITH_ICONS=1
SET_DEFAULT_BROWSER=0
RUN_SYNC=1

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --copy              Copy files instead of creating symlinks
  --no-hypr           Skip installing ~/.config/hypr/ardia.lua & hyprland.lua include
  --no-icons          Skip installing papercraft/arcade Ardia SVG icon templates
  --default-browser   Set ardia.desktop as the XDG default web browser
  --no-sync           Skip running initial omarchy-ardia-sync
  --prefix-bin DIR    Install binaries into DIR (default: ~/.local/bin)
  -h, --help          Show this help message
EOF
}

while (( $# > 0 )); do
  case "$1" in
    --copy) COPY_MODE=1; shift ;;
    --no-hypr) WITH_HYPR=0; shift ;;
    --no-icons) WITH_ICONS=0; shift ;;
    --default-browser) SET_DEFAULT_BROWSER=1; shift ;;
    --no-sync) RUN_SYNC=0; shift ;;
    --prefix-bin)
      BIN_DIR="${2:?--prefix-bin requires a directory}"
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *)
      echo "install.sh: unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
  esac
done

chmod +x \
  "$REPO_DIR/bin/omarchy-ardia" \
  "$REPO_DIR/bin/omarchy-ardia-sync" \
  "$REPO_DIR/hooks/theme-set.d/ardia" \
  "$REPO_DIR/hooks/font-set.d/ardia" \
  "$REPO_DIR/install.sh" \
  "$REPO_DIR/uninstall.sh"

install_file() {
  local src="$1"
  local dst="$2"
  local mode="${3:-}"
  mkdir -p "$(dirname -- "$dst")"
  if (( COPY_MODE )); then
    rm -f "$dst"
    cp "$src" "$dst"
    [[ -z "$mode" ]] || chmod "$mode" "$dst"
  else
    ln -sfn "$src" "$dst"
  fi
}

echo "Installing omarchy-ardia binaries to $BIN_DIR..."
install_file "$REPO_DIR/bin/omarchy-ardia" "$BIN_DIR/omarchy-ardia" 755
install_file "$REPO_DIR/bin/omarchy-ardia-sync" "$BIN_DIR/omarchy-ardia-sync" 755

echo "Installing Omarchy theme template and hooks..."
install_file "$REPO_DIR/themed/ardia.json.tpl" "$XDG_CONFIG/omarchy/themed/ardia.json.tpl" 644
install_file "$REPO_DIR/hooks/theme-set.d/ardia" "$XDG_CONFIG/omarchy/hooks/theme-set.d/ardia" 755
install_file "$REPO_DIR/hooks/font-set.d/ardia" "$XDG_CONFIG/omarchy/hooks/font-set.d/ardia" 755

if (( WITH_ICONS )); then
  echo "Installing dynamic Omarchy app icons (papercraft & arcade)..."
  install_file "$REPO_DIR/icons/papercraft/ardia.svg.tpl" "$XDG_CONFIG/omarchy/icons/papercraft/ardia.svg.tpl" 644
  install_file "$REPO_DIR/icons/arcade/ardia.svg.tpl" "$XDG_CONFIG/omarchy/icons/arcade/ardia.svg.tpl" 644
  if command -v omarchy-theme-set-icons >/dev/null 2>&1; then
    omarchy-theme-set-icons || true
  fi
fi

if (( WITH_HYPR )); then
  echo "Installing Hyprland rules to $XDG_CONFIG/hypr/ardia.lua..."
  install_file "$REPO_DIR/hypr/ardia.lua" "$XDG_CONFIG/hypr/ardia.lua" 644

  HYPRLAND_LUA="$XDG_CONFIG/hypr/hyprland.lua"
  if [[ -f "$HYPRLAND_LUA" ]] && ! grep -q 'require("hypr\.ardia")' "$HYPRLAND_LUA"; then
    cat >>"$HYPRLAND_LUA" <<'EOF'

-- omarchy-ardia: begin
require("hypr.ardia")
-- omarchy-ardia: end
EOF
    echo "Added require(\"hypr.ardia\") to $HYPRLAND_LUA"
  fi
fi

OMARCHY_CONF="$XDG_CONFIG/omarchy/ardia.conf"
if [[ ! -e "$OMARCHY_CONF" ]]; then
  mkdir -p "$(dirname -- "$OMARCHY_CONF")"
  cp "$REPO_DIR/config/ardia.conf.sample" "$OMARCHY_CONF"
  echo "Created default config at $OMARCHY_CONF"
fi

if (( RUN_SYNC )); then
  if [[ -d "$XDG_STATE/omarchy/current/theme" || -d "$XDG_CONFIG/omarchy/current/theme" ]]; then
    echo "Syncing current Omarchy theme to Ardia..."
    "$BIN_DIR/omarchy-ardia-sync" --verbose || true
  else
    echo "No active Omarchy theme detected yet; Ardia will sync automatically on next theme change."
  fi
fi

if (( SET_DEFAULT_BROWSER )); then
  "$BIN_DIR/omarchy-ardia" default-browser
fi

echo "Done! Tip: in Ardia, enable Settings > Advanced > Command line and automation > ardia command so the sidebar backdrop updates live too."
