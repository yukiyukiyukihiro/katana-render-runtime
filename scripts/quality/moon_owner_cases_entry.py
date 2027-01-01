from __future__ import annotations
import argparse
from moon_owner_cases_fixture import MoonOwnerFixtureBase


class MoonOwnerEntryTest(MoonOwnerFixtureBase):
    def test_actual_owner_has_supported_entry_and_no_early_return(self) -> None:
        result = self.inspect(self.source)
        self.assertIs(result["valid"], True)
        self.assertEqual(result["contract"], "moon-owner-host-evidence-barrier-v3")

    def test_owner_rejects_explicit_lazy_imports(self) -> None:
        for statement in ("import argparse", "from typing import TypedDict"):
            with self.subTest(statement=statement):
                self.assertEqual(self.source.count(statement), 1)
                mutated = self.source.replace(statement, f"lazy {statement}", 1)
                self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_rejects_obsolete_coverage_dependency_order(self) -> None:
        current = 'assert coverage.get("deps") == ["unit-test"]'
        obsolete = 'assert coverage.get("deps") == ["performance-coverage"]'
        self.assertEqual(self.source.count(current), 1)
        self.assertIs(self.inspect(self.source.replace(current, obsolete, 1))["valid"], False)

    def test_receipt_scope_distinguishes_fixture_subsets_from_full_run(self) -> None:
        owner, _ = self.scheduler_owner_phases()
        cases = (
            ("CAS subset", argparse.Namespace(cas_integrity_only=True, direct_inputs_only=False), "cas-integrity"),
            ("direct-input subset", argparse.Namespace(cas_integrity_only=False, direct_inputs_only=True), "direct-inputs"),
            ("full fixture", argparse.Namespace(cas_integrity_only=False, direct_inputs_only=False), "full"),
        )
        for label, args, expected in cases:
            with self.subTest(scope=label):
                self.assertEqual(owner.requested_scope(args), expected)

    def test_main_rejects_direct_early_success(self) -> None:
        mutated = self.source.replace(
            "def main() -> int:\n", "def main() -> int:\n    return 0\n", 1
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_main_rejects_conditional_early_success(self) -> None:
        mutated = self.source.replace(
            "def main() -> int:\n",
            "def main() -> int:\n    if True:\n        return 0\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_main_rejects_noop_control_wrapper(self) -> None:
        mutated = self.source.replace(
            "    parser = argparse.ArgumentParser(description=__doc__)\n",
            "    if False:\n        parser = argparse.ArgumentParser(description=__doc__)\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_main_rejects_success_exit_before_checks(self) -> None:
        mutated = self.source.replace(
            "    parser = argparse.ArgumentParser(description=__doc__)\n",
            "    raise SystemExit(0)\n    parser = argparse.ArgumentParser(description=__doc__)\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_main_guard_must_invoke_main(self) -> None:
        mutated = self.source.replace(
            "raise SystemExit(main())", "raise SystemExit(0)", 1
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_invoke_rejects_early_success(self) -> None:
        mutated = self.source.replace(
            "    completed = subprocess.run(\n",
            "    return {}\n    completed = subprocess.run(\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_invoke_rejects_conditional_bypass(self) -> None:
        mutated = self.source.replace(
            "    completed = subprocess.run(\n",
            "    if True:\n        return {}\n    completed = subprocess.run(\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_miss_rejects_early_success(self) -> None:
        mutated = self.source.replace(
            "def miss(ctx: MoonFixture, label: str) -> None:\n",
            "def miss(ctx: MoonFixture, label: str) -> None:\n    return\n",
            1,
        )
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_rejects_decorators_dead_calls_and_rebound_entry(self) -> None:
        mutations = [
            (
                "decorated-main",
                "def main() -> int:\n",
                "def skip_owner(function: object):\n    return lambda: 0\n\n\n@skip_owner\ndef main() -> int:\n",
            ),
            (
                "dead-subprocess",
                "    completed = subprocess.run(\n",
                "    completed = False and subprocess.run(\n",
            ),
            (
                "rebound-entry",
                'if __name__ == "__main__":',
                '__name__ = "not-main"\nif __name__ == "__main__":',
            ),
        ]
        for label, original, replacement in mutations:
            with self.subTest(label=label):
                self.assertEqual(self.source.count(original), 1)
                self.assertIs(
                    self.inspect(self.source.replace(original, replacement, 1))[
                        "valid"
                    ],
                    False,
                )

    def test_owner_rejects_bypassed_scheduler_failure_barrier(self) -> None:
        marker = "assert scheduler_failure_barrier_is_closed(failure_phases)"
        self.assertEqual(self.source.count(marker), 1)
        mutated = self.source.replace(marker, "assert True", 1)
        self.assertIs(self.inspect(mutated)["valid"], False)

    def test_owner_rejects_bypassed_acquisition_failure_barrier(self) -> None:
        marker = """assert all(
        phase not in acquisition_phases for phase in SCHEDULER_NATIVE_PHASES
    ), f"Consumer or native ran after failed acquisition: {acquisition_phases}"""
        self.assertEqual(self.source.count(marker), 1)
        self.assertIs(self.inspect(self.source.replace(marker, "assert True", 1))["valid"], False)
