from __future__ import annotations

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))

from cargo_capacity_guard_state import (
    REFERENCE_BASELINE_BYTES,
    REFERENCE_THRESHOLD_BYTES,
    REFERENCE_FACTOR as REFERENCE_FACTOR,
    REFERENCE_STATE_PATH as REFERENCE_STATE_PATH,
)

LOCAL_CAPACITY_BASELINE = REFERENCE_BASELINE_BYTES
LOCAL_CAPACITY_THRESHOLD = REFERENCE_THRESHOLD_BYTES
HISTORICAL_CAPACITY_BASELINE = 2_363_047_936
PROTECTED_REGISTRY_SCHEMA = "krr-protected-refs-successor-v1"
