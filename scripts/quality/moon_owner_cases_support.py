from __future__ import annotations
import importlib.util
import sys
from pathlib import Path
from types import ModuleType


SCRIPT = Path(__file__).with_name("owned_python_owner_contract.py")

def load_contract() -> ModuleType:
    spec = importlib.util.spec_from_file_location("owned_python_owner_contract", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError("owner AST contract module could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
