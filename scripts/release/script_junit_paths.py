from __future__ import annotations

import re
from pathlib import Path
import runtime_script_profiles as profiles


COUNT_KEYS = ("tests", "failures", "errors", "skipped")


PRODUCER_NAMES = (
    "runtime-asset-script-other",
    "runtime-unused-script-regression",
    *sorted(profiles.RUNTIME_SCRIPT_PROFILES),
    *sorted(profiles.QUALITY_SCRIPT_PROFILES),
)


class RuntimeScriptJUnitError(ValueError):
    """Raised for an unsupported or failing Bun JUnit report."""


def require_output_path(
    relative: str, suffix: str, producer: str, epoch: str | None = None
) -> Path:
    path = Path(relative)
    expected_name = f"{producer}.json" if suffix == ".json" else None
    if (
        producer not in PRODUCER_NAMES
        or path.is_absolute()
        or ".." in path.parts
        or len(path.parts) != 4
        or path.suffix != suffix
        or path.parts[:3]
        != ("tmp", "quality", "runtime-script-results")
        or (expected_name is not None and path.name != expected_name)
        or (
            suffix == ".xml"
            and re.fullmatch(
                re.escape(producer)
                + "-"
                + (re.escape(epoch) if epoch is not None else r"[0-9a-f]{64}")
                + r"-group-[0-9]{3}\.xml",
                path.name,
            )
            is None
        )
    ):
        raise RuntimeScriptJUnitError("result path is outside the fixed output directory")
    return path


def require_current_output_path(relative: str, suffix: str, producer: str) -> Path:
    path = Path(relative)
    if (
        producer not in PRODUCER_NAMES
        or suffix != ".xml"
        or path.is_absolute()
        or ".." in path.parts
        or len(path.parts) != 4
        or path.suffix != suffix
        or path.parts[:3] != ("tmp", "quality", "runtime-script-results")
        or re.fullmatch(
            re.escape(producer) + r"-current-group-[0-9]{3}\.xml", path.name
        )
        is None
    ):
        raise RuntimeScriptJUnitError("current JUnit path is outside the fixed output set")
    return path
