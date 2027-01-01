from __future__ import annotations
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


SCRIPT = ROOT / "scripts/release/update_html_performance_harness_lock.py"


SPEC = importlib.util.spec_from_file_location("update_harness_lock", SCRIPT)


if SPEC is None or SPEC.loader is None:
    raise ImportError("harness lock updater unavailable")


MODULE = importlib.util.module_from_spec(SPEC)


SPEC.loader.exec_module(MODULE)
