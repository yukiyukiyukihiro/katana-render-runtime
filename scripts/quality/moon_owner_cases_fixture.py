from __future__ import annotations
import importlib.util
import moon_probe_scheduler
import sys
import unittest
from pathlib import Path
from types import ModuleType
from moon_owner_cases_support import load_contract


class MoonOwnerFixtureBase(unittest.TestCase):
    contract: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.contract = load_contract()

    def setUp(self) -> None:
        self.owner_path = Path(__file__).with_name("moon_cache_contract_test.py")
        names = (
            "moon_cache_contract_test.py",
            "moon_cache_behavior.py",
            "moon_cache_hydration.py",
            "moon_cache_integrity.py",
            "moon_direct_scenarios.py",
            "moon_direct_workspace.py",
            "moon_probe_binding.py",
            "moon_probe_coverage.py",
            "moon_probe_execution.py",
            "moon_probe_fixture.py",
            "moon_probe_inputs.py",
            "moon_probe_report.py",
            "moon_probe_scheduler.py",
            "moon_probe_tasks.py",
            "moon_scheduler_barriers.py",
            "moon_scheduler_bootstrap.py",
        )
        self.source = "\n# --- moon owner module ---\n".join(
            self.owner_path.with_name(name).read_text() for name in names
        )

    def inspect(self, source: str) -> dict[str, object]:
        function = getattr(self.contract, "inspect_owner", None)
        if not callable(function):
            raise AssertionError("owner AST contract entry must be callable")
        result = function(source)
        if not isinstance(result, dict):
            raise AssertionError("owner AST contract must return an object")
        return result

    def scheduler_owner_phases(self) -> tuple[ModuleType, list[str]]:
        spec = importlib.util.spec_from_file_location("moon_cache_contract_test", self.owner_path)
        if spec is None or spec.loader is None:
            raise AssertionError("scheduler owner could not be loaded")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module, list(moon_probe_scheduler.SCHEDULER_EVENT_PHASES)
