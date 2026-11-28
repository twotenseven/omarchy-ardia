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
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"

usage() {
  cat <<'EOF'
Usage: ./uninstall.sh [--prefix-bin DIR]

Removes omarchy-ardia hooks, templates, icons, Hyprland rules, binaries,
and restores Ardia's config.json and saved profile looks.
EOF
}

while (( $# > 0 )); do
  case "$1" in
    --prefix-bin)
      BIN_DIR="${2:?--prefix-bin requires a directory}"
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *)
      echo "uninstall.sh: unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
  esac
done

SYNC_BIN=""
for cand in \
  "$BIN_DIR/omarchy-ardia-sync" \
  "$REPO_DIR/bin/omarchy-ardia-sync" \
  "$BIN_DIR/ardia-omarchy-sync"; do
  if [[ -x "$cand" ]]; then
    SYNC_BIN="$cand"
    break
  fi
done

if [[ -n "$SYNC_BIN" ]]; then
  "$SYNC_BIN" --restore --remove-theme --verbose || true
fi

rm -f \
  "$XDG_CONFIG/omarchy/themed/ardia.json.tpl" \
  "$XDG_CONFIG/omarchy/hooks/theme-set.d/ardia" \
  "$XDG_CONFIG/omarchy/hooks/font-set.d/ardia" \
  "$XDG_CONFIG/omarchy/icons/papercraft/ardia.svg.tpl" \
  "$XDG_CONFIG/omarchy/icons/arcade/ardia.svg.tpl" \
  "$XDG_CONFIG/hypr/ardia.lua"

HYPRLAND_LUA="$XDG_CONFIG/hypr/hyprland.lua"
if [[ -f "$HYPRLAND_LUA" ]] && grep -qE -- '-- (omarchy-ardia|ardia-omarchy): begin' "$HYPRLAND_LUA"; then
  tmp_hypr="$(mktemp "${HYPRLAND_LUA}.XXXXXX")"
  awk '
    /^-- (omarchy-ardia|ardia-omarchy): begin$/ { skip = 1; next }
    /^-- (omarchy-ardia|ardia-omarchy): end$/   { skip = 0; next }
    !skip { print }
  ' "$HYPRLAND_LUA" >"$tmp_hypr"
  # Strip trailing blank lines added before the block if any
  python3 - "$tmp_hypr" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
text = p.read_text(encoding="utf-8")
text = text.rstrip("\n") + ("\n" if text.strip() else "")
p.write_text(text, encoding="utf-8")
PY
  mv "$tmp_hypr" "$HYPRLAND_LUA"
fi

rm -f \
  "$BIN_DIR/omarchy-ardia" \
  "$BIN_DIR/omarchy-ardia-sync" \
  "$BIN_DIR/ardia-omarchy" \
  "$BIN_DIR/ardia-omarchy-sync"

if command -v omarchy-theme-set-icons >/dev/null 2>&1; then
  omarchy-theme-set-icons || true
fi

echo "Uninstalled omarchy-ardia integration."
