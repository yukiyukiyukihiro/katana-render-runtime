from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from cargo_capacity_guard import (
    JsonObject, _object, _text,
)


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))


REQUEST_ENV = "KRR_NATIVE_CLI_GUARD_REQUEST"


REQUEST_SHA_ENV = "KRR_NATIVE_CLI_GUARD_REQUEST_SHA256"


REQUEST_SCHEMA = "krr-native-cli-guard-request-v2"


OBSERVATION_SCHEMA = "krr-native-cli-guard-observation-v2"


REQUEST_FIELDS = frozenset((
    "schema", "attemptToken", "cwd", "target", "binaryPath", "issuedMonotonicNs",
    "expiresMonotonicNs", "cargo", "rustc", "cargoLauncher", "rustcLauncher",
    "sourceManifest", "sourceDigest", "metadata",
    "metadataObservation", "expectedPackage", "expectedTarget", "environment",
    "environmentSha256", "guardCodePins", "capacityAdmission",
))


BUILD_FLAGS = ["build", "-p", "katana-render-runtime-cli"]


JSON_FLAG = "--message-format=json-render-diagnostics"


REQUEST_TTL_NS = 120_000_000_000


BUILD_LIMIT_SECONDS = 1800


TERMINATE_LIMIT_SECONDS = 2


REAP_LIMIT_SECONDS = 10


EMPTY_JUST_ENVIRONMENT_KEYS = frozenset((
    "KRR_BUILD_RECEIPT", "MERMAID_RASTER_SESSION_CONFIG", "MERMAID_RASTER_SESSION_CONFIG_SHA",
    "MERMAID_RASTER_BINDING_CONFIG", "MERMAID_RASTER_BINDING_CONFIG_SHA",
))


ENVIRONMENT_KEYS = frozenset((
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TERM",
    "TMPDIR", "SHELL", "RUSTFLAGS", "RUSTUP_TOOLCHAIN", "CARGO_CAPACITY_PROTECTED_REFS", "CARGO_TARGET_DIR",
    "PWD", "SHLVL", "_", "__CF_USER_TEXT_ENCODING", "CARGO", "CARGO_BUILD_JOBS", "TEST_THREADS",
)) | EMPTY_JUST_ENVIRONMENT_KEYS


JUST_DEFAULT_CONCURRENCY = "2"


RUSTUP_QUERY_EVIDENCE: list[JsonObject] = []


RUSTUP_QUERY_ATTEMPT: Path | None = None


def require(ok: bool, label: str) -> None:
    if not ok:
        raise RuntimeError(label)


def exact(value: object, fields: frozenset[str] | set[str], label: str) -> JsonObject:
    result = _object(value, label)
    require(set(result) == fields, label + " field set differs")
    return result


def unique_object(pairs: list[tuple[str, object]]) -> JsonObject:
    result: JsonObject = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_json(raw: bytes) -> JsonObject:
    try:
        return _object(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object), "JSON")
    except (ValueError, UnicodeError) as error:
        raise RuntimeError("invalid UTF-8 JSON") from error


def digest(value: object) -> str:
    text = _text(value, "SHA256")
    require(re.fullmatch(r"[0-9a-f]{64}", text) is not None, "invalid SHA256")
    return text
