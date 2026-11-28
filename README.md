<img src="assets/icon.svg" width="64" height="64" alt="">

# Omarchy Ardia

Seamless [Omarchy](https://omarchy.org) theme, font, Hyprland, icon, and default-browser integration for the [Ardia](https://github.com/ardia-browser/ardia) browser — built exclusively on Omarchy's official user extension directories (`~/.config/omarchy/`, `~/.config/hypr/`) and Ardia's native hot-reloading Linux config & control socket APIs, without modifying `/usr/share/omarchy`.

## What Gets Integrated

- **Live Theme Sync (`themes/omarchy.json` + `config.json`)**: Translates the active Omarchy theme (`colors.toml` or legacy `alacritty.toml`, plus `light.mode` / auto-luminance detection) into all 87 Ardia color roles across both `dark` and `light` palettes with WCAG contrast checks, keeping Incognito windows genuinely dark even when using a light Omarchy theme. Ardia's native `inotify` watcher applies changes immediately without restarting.
- **Live Sidebar & Window Backdrop (`ArdiaControl.sock`)**: Updates profile gradient backdrops via Ardia's control socket (`hello` protocol 4, `profiles.list`, `profiles.setLook`) with `translucency: 0` so the sidebar matches Omarchy's exact background and accent colors. Snapshots original profile looks so `restore` / `uninstall.sh` reverts cleanly.
- **Non-Destructive Hook Behavior**: On theme/font switches, hooks skip untouched machines where `~/.config/ardia` doesn't exist, keep `themes/omarchy.json` updated even if you temporarily switch to another Ardia theme, and preserve explicit non-`omarchy` theme selections unless `--activate` is passed.
- **Corner Radius Sync**: Reads Hyprland's live `decoration:rounding` (`omarchy hyprland corners`) and maps it into Ardia's `metrics.radius` (`row`, `pinned`, `tile`, `control`, `toolbar`, `panel`, `sheet`).
- **Font Sync**: Follows `omarchy font set` (`font-set.d/ardia` + `omarchy-font-current` / `fc-match`) into Ardia's `type.mono` (and optionally `type.family`).
- **Omarchy Theme Template (`themed/ardia.json.tpl`)**: Automatically renders `~/.local/state/omarchy/current/theme/ardia.json` during `omarchy-theme-set-templates`.
- **Hyprland Window Rules (`hypr/ardia.lua`)**: Tags `^ardia$` with `+chromium-based-browser` (`tile = true`) and floats/centers `^ardia-(little|settings|import)$`.
- **Dynamic App Icons**: Provides `papercraft` and `arcade` `.svg.tpl` app icons for `ardia.desktop` using Omarchy's theme icon palette (`omarchy-ardia status` notes if a desktop entry hardcodes a static `Icon=/...` path).
- **Browser Lifecycle CLI (`omarchy-ardia`)**: Includes official Linux x64 installation with SHA-256 verification (`install-ardia`), default browser setup (`default-browser`), schema verification (`check`), and live diagnostics (`status`).

## Quick Start

1. **Clone the repository**:

   ```bash
   git clone https://github.com/twotenseven/omarchy-ardia.git
   cd omarchy-ardia
   ```

2. **Install Ardia** (if not already installed on x86_64 Linux):

   ```bash
   ./bin/omarchy-ardia install-ardia        # Official tarball via install.sh --prefix /usr
   # or build & install via Arch makepkg:
   ./bin/omarchy-ardia install-ardia --pkg
   ```

3. **Install the Omarchy integration**:

   ```bash
   ./install.sh
   ```

   Pass `--default-browser` to also register `ardia.desktop` as the XDG default web browser, or `--copy` to copy files instead of symlinking.

4. **Enable live sidebar backdrop sync in Ardia**:

   Open Ardia **Settings › Advanced › Command line and automation** and turn on **ardia command** (`cliControl`). Once enabled, `ArdiaControl.sock` listens in `~/.config/ardia/ArdiaControl.sock` and every `omarchy theme set` updates your sidebar backdrop live.

## CLI Usage (`omarchy-ardia`)

```bash
omarchy-ardia status                  # Show Ardia, socket, theme, and hook status
omarchy-ardia sync                    # Manually sync the current Omarchy theme
omarchy-ardia sync --theme nord       # Sync a specific Omarchy theme
omarchy-ardia sync --hook --activate  # Run hook and switch config theme to omarchy
omarchy-ardia sync --dry-run          # Preview generated JSON without writing
omarchy-ardia check                   # Validate config.json & themes/omarchy.json
omarchy-ardia default-browser         # Set ardia.desktop as XDG default browser
omarchy-ardia config --init           # Create ~/.config/omarchy/ardia.conf
omarchy-ardia restore --remove-theme  # Revert theme & saved profile looks
```

## Configuration (`~/.config/omarchy/ardia.conf`)

Run `omarchy-ardia config --init` (created automatically by `install.sh`) to customize behavior:

| Variable | Values | Default | Effect |
| --- | --- | --- | --- |
| `OMARCHY_ARDIA_BACKDROP` | `all`, `default`, `off` | `all` | Which profiles get sidebar backdrop updates over `ArdiaControl.sock` |
| `OMARCHY_ARDIA_ACCENT_GRADIENT` | `subtle`, `flat` | `subtle` | Subtle accent-tinted gradient vs flat background fill |
| `OMARCHY_ARDIA_SYNC_APPEARANCE` | `1`, `0` | `1` | Sync Ardia `settings.appearance` (`dark`/`light`) to Omarchy mode |
| `OMARCHY_ARDIA_SYNC_CORNERS` | `1`, `0` | `1` | Sync Hyprland `decoration:rounding` into `metrics.radius` |
| `OMARCHY_ARDIA_SYNC_FONT` | `mono`, `all`, `off` | `mono` | Sync active Omarchy font to `type.mono` or both `type.mono` & `type.family` |

## Custom Per-Theme Overrides

If an Omarchy theme directory (e.g. `~/.config/omarchy/themes/my-theme/ardia.json`) ships its own `ardia.json`, `omarchy-ardia-sync` validates it against Ardia's theme schema and merges its custom role overrides, `layout`, `icons`, and unset `metrics`/`type` fields on top of the generated theme.

## Uninstalling

```bash
./uninstall.sh
```

This removes all installed hooks, templates, icons, `hypr/ardia.lua`, the `require("hypr.ardia")` block in `hyprland.lua`, and binaries, and restores Ardia's `config.json` (`theme: null`) and backed-up profile looks.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
bash tests/test_install.sh
```
