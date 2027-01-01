from __future__ import annotations
import moon_probe_scheduler
from moon_owner_cases_fixture import MoonOwnerFixtureBase


class MoonOwnerOrderingTest(MoonOwnerFixtureBase):
    def test_scheduler_host_and_evidence_order_rejects_missing_duplicate_and_parallel_events(self) -> None:
        _, phases = self.scheduler_owner_phases()
        validate = moon_probe_scheduler.scheduler_success_order_valid
        self.assertIs(validate(phases), True)
        phase_roles = {
            "static": "static",
            "host-preparation": "rust-facts-host-prebuild",
            "evidence": "mathjax-owned-evidence",
            "producer": "runtime-classic-generation-evidence",
            "verify": "runtime-unused-script-regression",
            "other": "runtime-asset-script-other",
            "owned-source-inventory": "runtime-quality-owned-source-inventory-producer",
            "owned-validation-contract": "runtime-quality-owned-validation-contract-producer",
            "aggregate": "runtime-asset-script-test",
            "unit": "unit-test",
        }
        for role, phase in phase_roles.items():
            with self.subTest(role=role, phase=phase):
                self.assertIs(validate([item for item in phases if item != phase]), False)
                self.assertIs(validate([*phases, phase]), False)
                moved = [item for item in phases if item != phase]
                moved.insert(0, phase)
                self.assertIs(validate(moved), False)

    def test_source_reachability_is_required_before_static_completion(self) -> None:
        _, phases = self.scheduler_owner_phases()
        phase = "test-source-reachability"
        omitted = [item for item in phases if item != phase]
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(omitted), False)
        moved = list(omitted)
        moved.insert(moved.index("static") + 1, phase)
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(moved), False)
        moved = list(omitted)
        moved.insert(moved.index("static"), phase)
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(moved), True)

    def test_quality_producers_remain_independently_schedulable(self) -> None:
        _, phases = self.scheduler_owner_phases()
        first = phases.index("runtime-quality-owned-source-inventory-producer")
        second = phases.index("runtime-quality-owned-validation-contract-producer")
        phases[first], phases[second] = phases[second], phases[first]
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(phases), True)
        final = phases.index("runtime-unused-script-regression")
        phases[second], phases[final] = phases[final], phases[second]
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(phases), False)

    def test_foundation_format_cannot_follow_host_preparation(self) -> None:
        _, phases = self.scheduler_owner_phases()
        phases.remove("fmt-check")
        phases.append("fmt-check")
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(phases), False)
