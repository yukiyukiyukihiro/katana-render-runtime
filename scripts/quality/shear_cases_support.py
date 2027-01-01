from __future__ import annotations
import importlib.util
from pathlib import Path
from types import ModuleType


SCRIPT = Path(__file__).with_name("cargo_shear_unlinked_source_gate.py")

def load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("cargo_shear_unlinked_source_gate", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError("gate module could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def report(message: str) -> dict[str, object]:
    return {
        "summary": {"errors": 0, "warnings": 1, "fixed": 0},
        "findings": [{
            "code": "shear/unlinked_files",
            "severity": "warning",
            "message": message,
            "help": "delete these files",
            "fixable": False,
        }],
    }

def metadata(*packages: tuple[str, Path]) -> dict[str, object]:
    return {
        "packages": [
            {"name": name, "manifest_path": str(root / "Cargo.toml")}
            for name, root in packages
        ]
    }
