from __future__ import annotations
import moon_probe_scheduler
import sys
import subprocess
from moon_owner_cases_fixture import MoonOwnerFixtureBase


class MoonOwnerBootstrapTest(MoonOwnerFixtureBase):
    def test_capacity_admission_cannot_follow_host_preparation(self) -> None:
        _, phases = self.scheduler_owner_phases()
        phases.remove("capacity-admission")
        host_index = phases.index("rust-facts-host-prebuild")
        phases.insert(host_index + 1, "capacity-admission")
        self.assertIs(moon_probe_scheduler.scheduler_success_order_valid(phases), False)

    def test_bootstrap_failure_assertion_cannot_be_removed_or_made_optional(self) -> None:
        mutations = [
            (
                "blocked phase assertion",
                """assert all(
            phase not in bootstrap_failure_phases for phase in blocked_phases
        )""",
                "assert True",
            ),
            (
                "foundation failure",
                '''(
            "foundation",
            {"foundation_failure": True},''',
                '''(
            "foundation",
            {"foundation_failure": False},''',
            ),
            (
                "preparation failure",
                '''(
            "preparation",
            {"preparation_failure": True},''',
                '''(
            "preparation",
            {"preparation_failure": False},''',
            ),
        ]
        for label, original, replacement in mutations:
            with self.subTest(label=label):
                self.assertEqual(self.source.count(original), 1)
                changed = self.source.replace(original, replacement, 1)
                self.assertNotEqual(changed, self.source)
                self.assertIs(self.inspect(changed)["valid"], False)

    def test_changed_owner_option_has_no_scheduler_projection(self) -> None:
        original = '    "cache": False,\n'
        self.assertEqual(self.source.count(original), 1)
        result = self.inspect(self.source.replace(original, '    "cache": True,\n', 1))
        self.assertIs(result["valid"], False)
        self.assertIsNone(result["schedulerTasks"])

    def test_optimized_actual_owner_refuses_before_cli_or_fixture(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-O", str(self.owner_path), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("Moon owner requires enabled Python assertions", completed.stderr)
        self.assertNotIn("usage:", completed.stdout)

    def test_owner_rejects_removed_debug_guard(self) -> None:
        guard = '    if not __debug__:\n        raise RuntimeError("Moon owner requires enabled Python assertions")\n'
        self.assertEqual(self.source.count(guard), 1)
        self.assertIs(self.inspect(self.source.replace(guard, "", 1))["valid"], False)

    def test_owner_accepts_comments_without_changing_ast(self) -> None:
        self.assertIs(
            self.inspect("# owner source annotation\n" + self.source)["valid"], True
        )
