from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as guard
import verify_html_performance_evidence as gate


JsonObject = dict[str, object]


PROCESS_SCHEMA = "krr-mermaid-raster-process-evidence-v1"


IDENTITY_SCHEMA = "katana-own-browser-identity-observation-v1"


SESSION_SCHEMA = "katana-mermaid-raster-producer-input-v1"


KNOWN_SCRIPTS = {
    "official": "scripts/mermaid/diagram-update.ts",
    "candidate": "scripts/mermaid/rasterize-svg-dir.ts",
}


RASTER_ENVIRONMENT_KEYS = frozenset((
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TMP", "TEMP",
    "SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "USERPROFILE", "LOCALAPPDATA",
    "APPDATA", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY",
    "__CF_USER_TEXT_ENCODING", "FONTCONFIG_FILE", "FONTCONFIG_PATH", "XDG_CACHE_HOME",
    "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "XDG_DATA_DIRS", "XDG_CONFIG_DIRS",
    "PLAYWRIGHT_BROWSERS_PATH", "PUPPETEER_EXECUTABLE_PATH",
    "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH", "PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH",
    "PLAYWRIGHT_WEBKIT_EXECUTABLE_PATH", "BROWSER", "CHROME_BIN", "CHROMIUM_BIN", "FIREFOX_BIN",
    "NODE_ENV", "TZ",
))


RENDER_ENVIRONMENT_PREFIXES = (
    "FONTCONFIG_", "XDG_", "PLAYWRIGHT_", "PUPPETEER_", "CHROME_", "CHROMIUM_", "FIREFOX_",
    "FREETYPE_", "PANGO_", "PANGOCAIRO_", "SKIA_", "LIBGL_", "MESA_", "VK_", "DYLD_", "LD_",
)


UNSUPPORTED_RENDER_ENVIRONMENT_KEYS = frozenset(("NODE_OPTIONS", "NODE_PATH", "BUN_OPTIONS"))


def raster_child_environment(environment: Mapping[str, str]) -> dict[str, str]:
    unsupported = sorted(
        key for key, value in environment.items()
        if value and (key in UNSUPPORTED_RENDER_ENVIRONMENT_KEYS
                      or key.startswith(RENDER_ENVIRONMENT_PREFIXES)
                      and key not in RASTER_ENVIRONMENT_KEYS)
    )
    guard.require(not unsupported,
                  "unsupported raster environment keys: " + ",".join(unsupported))
    return {key: value for key, value in environment.items() if key in RASTER_ENVIRONMENT_KEYS}


def _object(value: object, label: str) -> JsonObject:
    return gate._object(value, label)


def _text(value: object, label: str) -> str:
    return gate._text(value, label)


def _integer(value: object, label: str) -> int:
    return gate._integer(value, label)


def _timestamp(value: object, label: str) -> int:
    text = _text(value, label)
    guard.require(text.isdecimal(), f"{label} must be decimal")
    return int(text)


def _pin(path: Path) -> JsonObject:
    return guard.file_record(path)


def _require_absolute(path: Path, label: str) -> Path:
    guard.require(path.is_absolute() and path.resolve() == path, f"{label} must be absolute")
    return path


def _load_session(config: Path, expected_sha256: str) -> JsonObject:
    pin = _pin(config)
    guard.require(pin["sha256"] == expected_sha256, "raster config SHA differs")
    value = gate.read_json(config)
    guard.require(set(value) == {
        "schema", "diagnosticOnly", "accepted", "role", "attempt", "nonce", "inventory",
        "outputDir", "observerPython", "endpoints",
    }, "raster producer config fields differ")
    guard.require(value["schema"] == SESSION_SCHEMA and value["diagnosticOnly"] is True
                  and value["accepted"] is False, "raster producer config is not diagnostic")
    attempt = _require_absolute(Path(_text(value["attempt"], "raster attempt")), "raster attempt")
    guard.require(attempt.is_dir() and not attempt.is_symlink(), "raster attempt must be canonical")
    _text(value["nonce"], "raster nonce")
    role = value["role"]
    guard.require(role in ("official", "candidate"), "raster role differs")
    guard.require(isinstance(value["inventory"], list) and len(value["inventory"]) > 0,
                  "raster inventory missing")
    return value


def _path_pin(path: Path, label: str) -> JsonObject:
    _require_absolute(path, label)
    return _pin(path)


def _known_command(root: Path, session: JsonObject, config: Path, config_sha256: str,
                   role: str, bun: Path, fixtures: Path, input_dir: Path, output_dir: Path,
                   fixture_glob: str, mermaid_js: Path, zenuml_js: Path) -> list[str]:
    guard.require(role == session["role"], "requested raster role differs from config")
    configured_output = _require_absolute(Path(_text(session["outputDir"], "raster output")), "raster output")
    guard.require(configured_output == output_dir, "raster output differs from config")
    script = root / KNOWN_SCRIPTS.get(role, "")
    guard.require(script.is_file() and script.resolve() == script, "known raster script is missing")
    _path_pin(bun, "Bun executable")
    guard.require((bun.stat().st_mode & 0o111) != 0, "Bun executable is not executable")
    for path, label in ((fixtures, "fixtures"), (input_dir, "input directory"),
                        (output_dir, "output directory"), (mermaid_js, "Mermaid runtime"),
                        (zenuml_js, "ZenUML runtime")):
        _require_absolute(path, label)
    common = ["--theme", "dark", "--reference-mode", "strictVendorOriginal",
              "--reference-scope", "formal", "--raster-session-config", str(config),
              "--raster-session-config-sha", config_sha256]
    if role == "official":
        return [str(bun), "run", str(script), "--fixtures", str(fixtures), "--output", str(output_dir), *common,
                "--mermaid-js", str(mermaid_js), "--mermaid-zenuml-js", str(zenuml_js)]
    return [str(bun), "run", str(script), "--input", str(input_dir), "--output", str(output_dir),
            *common, "--fixtures-dir", str(fixtures), "--fixture-glob", fixture_glob]


def _start_ns(identity: str) -> int:
    match = re.fullmatch(r"([0-9]+)\.([0-9]{1,6})", identity)
    if match is None:
        raise ValueError("producer start identity is not a kernel timestamp")
    return int(match[1]) * 1_000_000_000 + int(match[2].ljust(6, "0")) * 1_000
