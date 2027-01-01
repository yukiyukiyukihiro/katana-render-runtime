from __future__ import annotations
import moon_probe_inputs
import ast
from moon_owner_cases_fixture import MoonOwnerFixtureBase


class MoonOwnerSchedulerTest(MoonOwnerFixtureBase):
    def test_scheduler_projection_comes_from_reviewed_owner_literals(self) -> None:
        declarations = {
            node.target.id: ast.literal_eval(node.value)
            for node in ast.parse(self.source).body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.value is not None
            and node.target.id in {"SCHEDULER_DEPENDENCIES", "SCHEDULER_TASK_OPTIONS"}
        }
        result = self.inspect(self.source)
        tasks = result["schedulerTasks"]
        self.assertIsInstance(tasks, dict)
        if not isinstance(tasks, dict):
            raise AssertionError("scheduler projection must be a dictionary")
        dependencies = declarations["SCHEDULER_DEPENDENCIES"]
        self.assertEqual(set(tasks), set(dependencies))
        for name, deps in dependencies.items():
            with self.subTest(task=name):
                self.assertEqual(tasks[name]["deps"], sorted(set(deps)))
                self.assertEqual(
                    tasks[name]["options"], declarations["SCHEDULER_TASK_OPTIONS"]
                )
        self.assertIsNone(tasks["static"]["leaf"])
        self.assertEqual(tasks["lint"]["leaf"], "lint")
        self.assertEqual(tasks["unit-test"]["deps"], ["runtime-asset-script-test"])
        self.assertEqual(
            declarations["SCHEDULER_DEPENDENCIES"]["runtime-asset-script-test"],
            [
                "runtime-asset-script-other",
                "runtime-unused-script-regression",
            ],
        )
        self.assertEqual(
            tasks["runtime-asset-script-test"]["deps"],
            [
                "runtime-asset-script-other",
                "runtime-unused-script-regression",
            ],
        )
        self.assertEqual(
            tasks["runtime-unused-script-regression"]["deps"],
            [
                "runtime-quality-owned-source-inventory-producer",
                "runtime-quality-owned-validation-contract-producer",
            ],
        )
        self.assertEqual(
            moon_probe_inputs.RUNTIME_UNUSED_LEAF_IDS,
            (
                "runtime-unused-fragment-loader",
                "runtime-unused-bundle-definitions",
                "runtime-unused-check",
                "runtime-unused-tool-fingerprint",
                "runtime-unused-mathjax",
                "runtime-unused-native-width",
                "runtime-unused-rust-classic",
            ),
        )
        self.assertEqual(
            moon_probe_inputs.RUNTIME_QUALITY_LEAF_IDS,
            (
                "runtime-quality-owned-source-inventory",
                "runtime-quality-owned-validation-contract",
            ),
        )
        for leaf in moon_probe_inputs.RUNTIME_QUALITY_LEAF_IDS:
            task_name = f"{leaf}-producer"
            with self.subTest(task=task_name):
                self.assertEqual(
                    tasks[task_name]["deps"], ["runtime-classic-generation-evidence"]
                )
                self.assertEqual(
                    tasks[task_name]["leaf"], "runtime-unused-script-verify-run"
                )
        self.assertEqual(
            tasks["runtime-asset-script-other"]["deps"],
            ["runtime-classic-generation-evidence"],
        )
        self.assertEqual(
            tasks["runtime-classic-generation-evidence"]["deps"],
            ["runtime-asset-script-preflight"],
        )
        self.assertEqual(
            tasks["runtime-asset-script-preflight"]["deps"],
            ["mathjax-owned-evidence"],
        )
        self.assertEqual(tasks["mathjax-owned-evidence"]["deps"], ["rust-facts-host-prebuild", "static"])
        self.assertEqual(tasks["rust-facts-host-prebuild"]["deps"], ["capacity-admission"])
        self.assertEqual(tasks["capacity-admission"]["deps"], ["source-static-foundation"])
        self.assertEqual(tasks["unit-test"]["leaf"], "unit-test")

    def test_performance_bootstrap_requires_runtime_preflight_after_static(self) -> None:
        marker = '''assert automation_performance.get("deps") == [
        "static",
        "runtime-asset-script-preflight",
    ]'''
        self.assertEqual(self.source.count(marker), 1)
        self.assertIs(
            self.inspect(
                self.source.replace(
                    marker,
                    'assert automation_performance.get("deps") == ["static"]',
                    1,
                )
            )["valid"],
            False,
        )

    def test_verify_runner_is_pinned_to_all_leaves(self) -> None:
        original = 'assert command == ["just", "runtime-unused-script-verify-run", leaf]'
        self.assertEqual(self.source.count(original), 1)
        changed = self.source.replace(
            original,
            'assert command == ["just", "runtime-unused-script-producer-run", leaf]',
            1,
        )
        self.assertIs(self.inspect(changed)["valid"], False)
