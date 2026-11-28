#!/usr/bin/env python3
"""Comprehensive unit and integration tests for omarchy-ardia."""

from __future__ import annotations

import fcntl
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNC_PATH = REPO_ROOT / "bin" / "omarchy-ardia-sync"

loader = importlib.machinery.SourceFileLoader("omarchy_ardia_sync", str(SYNC_PATH))
spec = importlib.util.spec_from_loader("omarchy_ardia_sync", loader)
assert spec is not None
sync_mod = importlib.util.module_from_spec(spec)
loader.exec_module(sync_mod)


OMARCHY_PALETTES: dict[str, str] = {
    "tokyo-night": """\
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
orange = "#eb927b"
green = "#9ece6a"
cyan = "#449dab"
blue = "#7aa2f7"
magenta = "#ad8ee6"
""",
    "nord": """\
mode = "dark"
accent = "#81a1c1"
selection = "#434c5e"
muted = "#4c566a"
background = "#2e3440"
dark_background = "#222730"
darker_background = "#191c23"
lighter_background = "#3b4252"
foreground = "#d8dee9"
dark_foreground = "#667080"
light_foreground = "#adb5c4"
bright_foreground = "#d8dee9"
red = "#bf616a"
yellow = "#ebcb8b"
green = "#a3be8c"
cyan = "#88c0d0"
blue = "#81a1c1"
magenta = "#b48ead"
""",
    "matte-black": """\
mode = "dark"
accent = "#e68e0d"
selection = "#2a2a2a"
muted = "#333333"
background = "#121212"
dark_background = "#0d0d0d"
darker_background = "#090909"
lighter_background = "#1e1e1e"
foreground = "#bebebe"
dark_foreground = "#555555"
light_foreground = "#8a8a8d"
bright_foreground = "#bebebe"
red = "#D35F5F"
yellow = "#b91c1c"
green = "#FFC107"
cyan = "#bebebe"
blue = "#e68e0d"
magenta = "#D35F5F"
""",
    "catppuccin-latte": """\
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
cyan = "#179299"
blue = "#1e66f5"
magenta = "#ea76cb"
""",
    "flexoki-light": """\
mode = "light"
accent = "#205EA6"
selection = "#CECDC3"
muted = "#B7B5AC"
background = "#FFFCF0"
dark_background = "#f2efe4"
darker_background = "#e5e2d8"
lighter_background = "#E6E4D9"
foreground = "#100F0F"
dark_foreground = "#878580"
light_foreground = "#403E3C"
bright_foreground = "#100F0F"
red = "#D14D41"
yellow = "#D0A215"
green = "#879A39"
cyan = "#3AA99F"
blue = "#205EA6"
magenta = "#CE5D97"
""",
    "white": """\
mode = "light"
accent = "#6e6e6e"
selection = "#c0c0c0"
muted = "#808080"
background = "#ffffff"
dark_background = "#f5f5f5"
darker_background = "#e8e8e8"
lighter_background = "#c0c0c0"
foreground = "#000000"
dark_foreground = "#c0c0c0"
light_foreground = "#000000"
bright_foreground = "#000000"
red = "#2a2a2a"
yellow = "#4a4a4a"
green = "#3a3a3a"
cyan = "#3e3e3e"
blue = "#1a1a1a"
magenta = "#2e2e2e"
""",
}


def render_omarchy_template(template_text: str, palette: dict[str, str]) -> str:
    """Simulate bin/omarchy-theme-set-templates substitution for tests."""
    out = template_text

    def rgb_str(hex_color: str) -> str:
        r, g, b = sync_mod.hex_to_rgb(hex_color)
        return f"{r},{g},{b}"

    def mix_sub(match: re.Match[str]) -> str:
        fn, k1, k2, amt = match.group(1), match.group(2), match.group(3), match.group(4)
        ratio = float(amt.rstrip("%"))
        if amt.endswith("%") or ratio > 1:
            ratio /= 100.0
        mixed = sync_mod.mix_hex(palette[k1], palette[k2], ratio)
        if fn == "mix_strip":
            return mixed[1:]
        if fn == "mix_rgb":
            return rgb_str(mixed)
        return mixed

    out = re.sub(
        r"\{\{\s*(mix(?:_strip|_rgb)?)\s+([A-Za-z0-9_]+)\s+([A-Za-z0-9_]+)\s+([0-9]+(?:\.[0-9]+)?%?)\s*\}\}",
        mix_sub,
        out,
    )
    for k, v in palette.items():
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            out = out.replace(f"{{{{ {k} }}}}", v)
            out = out.replace(f"{{{{ {k}_strip }}}}", v[1:])
            out = out.replace(f"{{{{ {k}_rgb }}}}", rgb_str(v))
    return out


class MockArdiaControlServer:
    """Thread-based AF_UNIX server simulating Ardia's control socket behavior."""

    def __init__(self, sock_path: Path, profiles: list[dict[str, object]], on_request: object = None) -> None:
        self.sock_path = sock_path
        self.profiles = profiles
        self.on_request = on_request
        self.requests: list[dict[str, object]] = []
        self.peer_closed_early = False
        self._stop = threading.Event()
        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self._server.bind(str(sock_path))
            self._server.listen(8)
            self._server.settimeout(0.1)
        except Exception:
            self._server.close()
            raise
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)
        self._server.close()

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.settimeout(1.0)
                buf = b""
                while not self._stop.is_set():
                    try:
                        chunk = conn.recv(65536)
                    except socket.timeout:
                        continue
                    if not chunk:
                        break
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        if not line:
                            continue
                        req = json.loads(line.decode("utf-8"))
                        self.requests.append(req)
                        reply = self._handle(req)
                        conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))

    def _handle(self, req: dict[str, object]) -> dict[str, object]:
        if callable(self.on_request):
            self.on_request(req)
        req_id = req["id"]
        method = req["method"]
        params = req.get("params") or {}
        assert isinstance(params, dict)
        if method == "hello":
            if params.get("protocol") != 4:
                return {"id": req_id, "error": {"code": "unsupported_protocol", "message": "need 4"}}
            return {"id": req_id, "result": {"app": "Ardia", "version": "0.2.49", "protocol": 4, "minClientProtocol": 4}}
        if method == "profiles.list":
            return {"id": req_id, "result": self.profiles}
        if method == "profiles.setLook":
            pid = params.get("profile")
            for p in self.profiles:
                if p["id"] == pid:
                    if "color" in params:
                        p["color"] = params["color"]
                    if "theme" in params:
                        p["theme"] = params["theme"]
                    return {"id": req_id, "result": p}
            return {"id": req_id, "error": {"code": "no_window", "message": "unknown profile"}}
        return {"id": req_id, "error": {"code": "unknown_method", "message": f"unknown {method}"}}


class SyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.env_patch = {
            "HOME": str(self.root / "home"),
            "XDG_CONFIG_HOME": str(self.root / "home" / ".config"),
            "XDG_STATE_HOME": str(self.root / "home" / ".local" / "state"),
            "XDG_RUNTIME_DIR": str(self.root / "runtime"),
            "ARDIA_DATA_DIR": str(self.root / "ardia-data"),
            "OMARCHY_PATH": str(self.root / "omarchy-sys"),
            "PATH": "/usr/bin:/bin",
        }
        self._old_env = {k: os.environ.get(k) for k in self.env_patch}
        os.environ.update(self.env_patch)
        os.environ.pop("ARDIA_CONFIG_HOME", None)
        (self.root / "home" / ".config").mkdir(parents=True, exist_ok=True)
        (self.root / "home" / ".local" / "state").mkdir(parents=True, exist_ok=True)
        (self.root / "runtime").mkdir(parents=True, exist_ok=True)
        (self.root / "ardia-data").mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _write_theme(self, slug: str, colors_toml: str, extra: dict[str, str] | None = None) -> Path:
        tdir = self.root / "home" / ".config" / "omarchy" / "themes" / slug
        tdir.mkdir(parents=True, exist_ok=True)
        if colors_toml:
            (tdir / "colors.toml").write_text(colors_toml, encoding="utf-8")
        for fname, content in (extra or {}).items():
            (tdir / fname).write_text(content, encoding="utf-8")
        return tdir

    def _set_current_theme(self, slug: str, source_dir: Path) -> None:
        cur = self.root / "home" / ".local" / "state" / "omarchy" / "current"
        cur.mkdir(parents=True, exist_ok=True)
        theme_cur = cur / "theme"
        if theme_cur.exists() or theme_cur.is_symlink():
            if theme_cur.is_symlink():
                theme_cur.unlink()
            else:
                for child in theme_cur.iterdir():
                    child.unlink()
                theme_cur.rmdir()
        theme_cur.mkdir()
        for child in source_dir.iterdir():
            if child.is_file():
                (theme_cur / child.name).write_text(child.read_text(encoding="utf-8"), encoding="utf-8")
        (cur / "theme.name").write_text(slug + "\n", encoding="utf-8")

    def test_all_builtin_omarchy_palettes_valid_and_readable(self) -> None:
        expected_modes = {
            "tokyo-night": "dark",
            "nord": "dark",
            "matte-black": "dark",
            "catppuccin-latte": "light",
            "flexoki-light": "light",
            "white": "light",
        }
        for slug, toml_text in OMARCHY_PALETTES.items():
            with self.subTest(theme=slug):
                tdir = self._write_theme(slug, toml_text)
                self._set_current_theme(slug, tdir)
                rc = sync_mod.main(["--corners", "6", "--font", "JetBrainsMono Nerd Font"])
                self.assertEqual(rc, 0)

                theme_path = Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json"
                cfg_path = Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "config.json"
                theme_doc = json.loads(theme_path.read_text(encoding="utf-8"))
                cfg_doc = json.loads(cfg_path.read_text(encoding="utf-8"))

                self.assertEqual(sync_mod.validate_theme(theme_doc), [])
                self.assertEqual(sync_mod.validate_config(cfg_doc), [])
                self.assertEqual(cfg_doc["theme"], "omarchy")
                self.assertEqual(cfg_doc["settings"]["appearance"], expected_modes[slug])

                for mode_key in ("dark", "light"):
                    roles = theme_doc[mode_key]
                    self.assertNotIn("dark", roles)
                    self.assertEqual(set(roles.keys()), sync_mod.ALL_ROLES)
                    self.assertIsInstance(roles["tabSelectedBorder"], list)
                    self.assertEqual(len(roles["tabSelectedBorder"]), 2)
                    self.assertGreaterEqual(sync_mod.contrast_ratio(roles["textPrimary"], roles["panel"]), 4.5)
                    self.assertGreaterEqual(sync_mod.contrast_ratio(roles["onAccent"], roles["accent"]), 3.0)
                    self.assertGreaterEqual(sync_mod.contrast_ratio(roles["onPrimary"], roles["goButton"]), 3.0)

                # Incognito safety: dark.panel must always be genuinely dark
                self.assertLess(sync_mod.relative_luminance(theme_doc["dark"]["panel"]), 0.2)
                self.assertGreater(sync_mod.relative_luminance(theme_doc["light"]["panel"]), 0.6)

    def test_legacy_ansi_aliases_light_mode_and_autodetect(self) -> None:
        ansi_toml = """\
color0 = "#f0ede4"
color1 = "#b83b3b"
color2 = "#4f7a38"
color3 = "#a67c00"
color4 = "#2858a8"
color5 = "#8e44ad"
color6 = "#2d8a8a"
color7 = "#1f1e1c"
color8 = "#7c7970"
color15 = "#000000"
"""
        tdir = self._write_theme("legacy-light", ansi_toml, extra={"light.mode": ""})
        palette, mode = sync_mod.resolve_palette(tdir)
        self.assertEqual(mode, "light")
        self.assertEqual(palette["background"], "#f0ede4")
        self.assertEqual(palette["accent"], "#2858a8")

        # Auto-luminance without mode or light.mode
        auto_light = self._write_theme("auto-light", 'bg = "#f4f4f0"\nfg = "#202020"\naccent = "#3366cc"\n')
        _, m1 = sync_mod.resolve_palette(auto_light)
        self.assertEqual(m1, "light")

        auto_dark = self._write_theme("auto-dark", 'bg = "#1a1b26"\nfg = "#c0caf5"\naccent = "#7aa2f7"\n')
        _, m2 = sync_mod.resolve_palette(auto_dark)
        self.assertEqual(m2, "dark")

    def test_custom_theme_shipped_ardia_json_override(self) -> None:
        custom = {
            "dark": {"accent": "#FF00AA"},
            "metrics": {"sidebarWidth": 260, "radius": {"row": 2, "panel": 4}},
            "type": {"scale": 1.1, "mono": "ShouldNotOverrideLiveMono"},
            "layout": {"hide": ["downloads"], "addressField": "bottom"},
            "icons": {"plus": "plus.circle"},
        }
        tdir = self._write_theme(
            "custom-nord",
            OMARCHY_PALETTES["nord"],
            extra={"ardia.json": json.dumps(custom)},
        )
        self._set_current_theme("custom-nord", tdir)
        rc = sync_mod.main(["--corners", "8", "--font", "FiraCode Nerd Font"])
        self.assertEqual(rc, 0)

        theme_path = Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json"
        doc = json.loads(theme_path.read_text(encoding="utf-8"))
        self.assertEqual(sync_mod.validate_theme(doc), [])
        self.assertEqual(doc["dark"]["accent"], "#FF00AA")
        self.assertEqual(doc["metrics"]["sidebarWidth"], 260)
        self.assertEqual(doc["metrics"]["radius"]["row"], 8)  # live corners won over custom radius
        self.assertEqual(doc["type"]["mono"], "FiraCode Nerd Font")  # live mono won
        self.assertEqual(doc["type"]["scale"], 1.1)
        self.assertEqual(doc["layout"], {"hide": ["downloads"], "addressField": "bottom"})
        self.assertEqual(doc["icons"], {"plus": "plus.circle"})

        # Without live corners, custom radius applies
        rc2 = sync_mod.main(["--corners", "off", "--font", "off"])
        self.assertEqual(rc2, 0)
        doc2 = json.loads(theme_path.read_text(encoding="utf-8"))
        self.assertEqual(doc2["metrics"]["radius"], {"row": 2, "panel": 4})
        self.assertEqual(doc2["type"]["mono"], "ShouldNotOverrideLiveMono")

    def test_corners_and_font_options(self) -> None:
        tdir = self._write_theme("tokyo-night", OMARCHY_PALETTES["tokyo-night"])
        self._set_current_theme("tokyo-night", tdir)

        for val, expected_panel in (("0", 0), ("6", 8), ("12", 15)):
            self.assertEqual(sync_mod.main(["--corners", val, "--font", "off"]), 0)
            doc = json.loads((Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json").read_text())
            self.assertEqual(sync_mod.validate_theme(doc), [])
            self.assertEqual(doc["metrics"]["radius"]["panel"], expected_panel)
            if val == "0":
                self.assertTrue(all(v == 0 for v in doc["metrics"]["radius"].values()))

        # Font modes: mono vs all vs off vs invalid (and legacy fallback)
        os.environ["OMARCHY_ARDIA_SYNC_FONT"] = "all"
        self.assertEqual(sync_mod.main(["--corners", "off", "--font", "JetBrainsMono Nerd Font"]), 0)
        doc_all = json.loads((Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json").read_text())
        self.assertEqual(doc_all["type"]["mono"], "JetBrainsMono Nerd Font")
        self.assertEqual(doc_all["type"]["family"], "JetBrainsMono Nerd Font")
        os.environ.pop("OMARCHY_ARDIA_SYNC_FONT", None)

        # Legacy ARDIA_OMARCHY_SYNC_FONT fallback remains honored when OMARCHY_ARDIA_* is unset
        os.environ["ARDIA_OMARCHY_SYNC_FONT"] = "all"
        self.addCleanup(os.environ.pop, "ARDIA_OMARCHY_SYNC_FONT", None)
        self.assertEqual(sync_mod.main(["--corners", "off", "--font", "FiraCode Nerd Font"]), 0)
        doc_legacy = json.loads((Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json").read_text())
        self.assertEqual(doc_legacy["type"]["family"], "FiraCode Nerd Font")
        os.environ.pop("ARDIA_OMARCHY_SYNC_FONT", None)

        # Too-long font rejected
        self.assertEqual(sync_mod.main(["--font", "A" * 65]), 2)

    def test_config_preservation_symlinks_and_corrupt_config_guard(self) -> None:
        tdir = self._write_theme("tokyo-night", OMARCHY_PALETTES["tokyo-night"])
        self._set_current_theme("tokyo-night", tdir)

        cfg_dir = Path(os.environ["ARDIA_DATA_DIR"]) / "config"
        (cfg_dir / "themes").mkdir(parents=True, exist_ok=True)
        real_store = self.root / "dotfiles"
        real_store.mkdir()

        real_cfg = real_store / "config.json"
        real_cfg.write_text(
            json.dumps(
                {
                    "$schema": "./config.schema.json",
                    "theme": "nord",
                    "settings": {
                        "tabLayout": "top",
                        "shortcuts": {"newTab": "cmd+shift+n"},
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        cfg_link = cfg_dir / "config.json"
        cfg_link.symlink_to(real_cfg)

        real_theme = real_store / "omarchy.json"
        real_theme.write_text("{}", encoding="utf-8")
        theme_link = cfg_dir / "themes" / "omarchy.json"
        theme_link.symlink_to(real_theme)

        self.assertEqual(sync_mod.main(["--corners", "off", "--font", "off"]), 0)
        self.assertTrue(cfg_link.is_symlink())
        self.assertTrue(theme_link.is_symlink())

        updated_cfg = json.loads(real_cfg.read_text(encoding="utf-8"))
        self.assertEqual(updated_cfg["theme"], "omarchy")
        self.assertEqual(updated_cfg["settings"]["tabLayout"], "top")
        self.assertEqual(updated_cfg["settings"]["shortcuts"], {"newTab": "cmd+shift+n"})
        self.assertEqual(updated_cfg["settings"]["appearance"], "dark")

        # Corrupted config.json must not be overwritten
        real_cfg.write_text("{not valid json", encoding="utf-8")
        self.assertEqual(sync_mod.main(["--corners", "off", "--font", "off"]), 1)
        self.assertEqual(real_cfg.read_text(encoding="utf-8"), "{not valid json")

    def test_control_socket_backdrop_and_restore(self) -> None:
        tdir = self._write_theme("tokyo-night", OMARCHY_PALETTES["tokyo-night"])
        self._set_current_theme("tokyo-night", tdir)

        profiles = [
            {"id": "p1", "name": "Personal", "color": "plum", "theme": None, "default": True},
            {"id": "p2", "name": "Work", "color": "blue", "theme": {"stops": [{"color": {"r": 0.1, "g": 0.2, "b": 0.8, "a": 1.0}, "x": 0.5, "y": 0.5}], "intensity": 0.6, "grain": 0, "texture": "grain", "translucency": 1, "mode": "auto"}, "default": False},
        ]
        # macOS sockaddr_un.sun_path is capped at 104 bytes; use a short socket path if TMPDIR is long.
        ardia_dir = Path(os.environ["ARDIA_DATA_DIR"])
        if len(str(ardia_dir / "ArdiaControl.sock")) >= 95:
            short_tmp = tempfile.TemporaryDirectory(dir="/tmp", prefix="ao-")
            self.addCleanup(short_tmp.cleanup)
            ardia_dir = Path(short_tmp.name)
            os.environ["ARDIA_DATA_DIR"] = str(ardia_dir)
        sock_path = ardia_dir / "ArdiaControl.sock"
        server = MockArdiaControlServer(sock_path, profiles)
        server.start()
        try:
            # First run updates all profiles and saves original looks
            self.assertEqual(sync_mod.main(["--corners", "off", "--font", "off"]), 0)
            methods = [r["method"] for r in server.requests]
            self.assertEqual(methods, ["hello", "profiles.list", "profiles.setLook", "profiles.setLook"])
            for p in profiles:
                th = p["theme"]
                self.assertIsInstance(th, dict)
                assert isinstance(th, dict)
                self.assertEqual(th["intensity"], 1.0)
                self.assertEqual(th["translucency"], 0.0)
                self.assertEqual(th["mode"], "dark")

            backup_file = Path(os.environ["XDG_STATE_HOME"]) / "omarchy" / "ardia-original-looks.json"
            self.assertTrue(backup_file.is_file())
            backup = json.loads(backup_file.read_text(encoding="utf-8"))
            self.assertEqual(backup["p1"], {"color": "plum", "theme": None})

            # Second switch should NOT overwrite existing original backup
            latte = self._write_theme("catppuccin-latte", OMARCHY_PALETTES["catppuccin-latte"])
            self._set_current_theme("catppuccin-latte", latte)
            self.assertEqual(sync_mod.main(["--corners", "off", "--font", "off", "--backdrop", "default"]), 0)
            self.assertEqual(profiles[0]["theme"]["mode"], "light")
            self.assertEqual(profiles[1]["theme"]["mode"], "dark")  # unchanged by --backdrop default

            # Restore brings back original looks and clears theme
            self.assertEqual(sync_mod.main(["--restore", "--remove-theme"]), 0)
            self.assertEqual(profiles[0]["color"], "plum")
            self.assertIsNone(profiles[0]["theme"])
            self.assertEqual(profiles[1]["color"], "blue")
            self.assertFalse(backup_file.exists())
            cfg = json.loads((Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "config.json").read_text())
            self.assertIsNone(cfg["theme"])
            self.assertFalse((Path(os.environ["ARDIA_DATA_DIR"]) / "config" / "themes" / "omarchy.json").exists())
        finally:
            server.stop()

    def test_template_and_icons_render_valid_outputs(self) -> None:
        tpl_text = (REPO_ROOT / "themed" / "ardia.json.tpl").read_text(encoding="utf-8")
        for slug in ("tokyo-night", "catppuccin-latte"):
            tdir = self._write_theme(slug, OMARCHY_PALETTES[slug])
            palette, _ = sync_mod.resolve_palette(tdir)
            rendered = render_omarchy_template(tpl_text, palette)
            self.assertNotIn("{{", rendered)
            doc = json.loads(rendered)
            self.assertEqual(sync_mod.validate_theme(doc, f"{slug}/ardia.json"), [])

        icon_tokens = {
            "icon_paper": "#f4f1e6",
            "icon_main": "#7aa2f7",
            "icon_mark": "#e0af68",
            "icon_shadow": "#1a1b26",
            "icon_edge": "#414868",
            "icon_body": "#24283b",
            "icon_ink": "#c0caf5",
        }
        for style in ("papercraft", "arcade"):
            raw_svg = (REPO_ROOT / "icons" / style / "ardia.svg.tpl").read_text(encoding="utf-8")
            svg = raw_svg
            for k, v in icon_tokens.items():
                svg = svg.replace(f"{{{{ {k} }}}}", v)
            self.assertNotIn("{{", svg)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))

    def test_hook_mode_omarchy_conventions(self) -> None:
        tdir = self._write_theme("tokyo-night", OMARCHY_PALETTES["tokyo-night"])
        self._set_current_theme("tokyo-night", tdir)

        ardia_dir = Path(os.environ["ARDIA_DATA_DIR"])
        shutil.rmtree(ardia_dir)

        # Unused-app guard: --hook must exit 0 without creating ARDIA_DATA_DIR
        self.assertEqual(sync_mod.main(["--hook", "--corners", "off", "--font", "off"]), 0)
        self.assertFalse(ardia_dir.exists())

        # Keep socket path within macOS sun_path limit
        if len(str(ardia_dir / "ArdiaControl.sock")) >= 95:
            short_tmp = tempfile.TemporaryDirectory(dir="/tmp", prefix="ao-")
            self.addCleanup(short_tmp.cleanup)
            ardia_dir = Path(short_tmp.name)
            os.environ["ARDIA_DATA_DIR"] = str(ardia_dir)
        (ardia_dir / "config").mkdir(parents=True, exist_ok=True)

        cfg_file = ardia_dir / "config" / "config.json"
        cfg_file.write_text(
            json.dumps({"$schema": "./config.schema.json", "theme": "nord", "settings": {"appearance": "light"}}) + "\n",
            encoding="utf-8",
        )

        lock_path = Path(os.environ["XDG_RUNTIME_DIR"]) / "omarchy-theme-set.lock"
        lock_free_on_hello: list[bool] = []

        def check_lock(req: dict[str, object]) -> None:
            if req.get("method") == "hello":
                with open(lock_path, "a+") as h:
                    try:
                        fcntl.flock(h.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        lock_free_on_hello.append(True)
                        fcntl.flock(h.fileno(), fcntl.LOCK_UN)
                    except BlockingIOError:
                        lock_free_on_hello.append(False)

        profiles = [{"id": "p1", "name": "Personal", "color": "plum", "theme": None, "default": True}]
        sock_path = ardia_dir / "ArdiaControl.sock"
        server = MockArdiaControlServer(sock_path, profiles, on_request=check_lock)
        server.start()
        try:
            # 1. --hook preserves non-omarchy theme choice & skips socket IPC, while updating omarchy.json
            self.assertEqual(sync_mod.main(["--hook", "--corners", "off", "--font", "off"]), 0)
            self.assertEqual(server.requests, [])
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            self.assertEqual(cfg["theme"], "nord")
            self.assertEqual(cfg["settings"]["appearance"], "light")
            theme_doc = json.loads((ardia_dir / "config" / "themes" / "omarchy.json").read_text(encoding="utf-8"))
            self.assertEqual(theme_doc["dark"]["panel"], "#1a1b26")

            # 2. --hook --activate takes ownership of config.json & releases theme lock before socket IPC
            self.assertEqual(sync_mod.main(["--hook", "--activate", "--corners", "off", "--font", "off"]), 0)
            self.assertEqual(lock_free_on_hello, [True])
            self.assertEqual([r["method"] for r in server.requests], ["hello", "profiles.list", "profiles.setLook"])
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            self.assertEqual(cfg["theme"], "omarchy")
            self.assertEqual(cfg["settings"]["appearance"], "dark")

            # 3. Once theme == "omarchy", --hook updates config.json & backdrop on theme change
            latte = self._write_theme("catppuccin-latte", OMARCHY_PALETTES["catppuccin-latte"])
            self._set_current_theme("catppuccin-latte", latte)
            self.assertEqual(sync_mod.main(["--hook", "--corners", "off", "--hook-font", "CaskaydiaMono Nerd Font"]), 0)
            self.assertEqual(lock_free_on_hello, [True, True])
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            self.assertEqual(cfg["settings"]["appearance"], "light")
            theme_doc = json.loads((ardia_dir / "config" / "themes" / "omarchy.json").read_text(encoding="utf-8"))
            self.assertEqual(theme_doc["type"]["mono"], "CaskaydiaMono Nerd Font")
            self.assertEqual(profiles[0]["theme"]["mode"], "light")

            # 4. OMARCHY_ARDIA_SYNC_FONT=off ignores --hook-font
            os.environ["OMARCHY_ARDIA_SYNC_FONT"] = "off"
            self.addCleanup(os.environ.pop, "OMARCHY_ARDIA_SYNC_FONT", None)
            self.assertEqual(sync_mod.main(["--hook", "--corners", "off", "--hook-font", "CaskaydiaMono Nerd Font"]), 0)
            theme_doc = json.loads((ardia_dir / "config" / "themes" / "omarchy.json").read_text(encoding="utf-8"))
            self.assertNotIn("type", theme_doc)
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
