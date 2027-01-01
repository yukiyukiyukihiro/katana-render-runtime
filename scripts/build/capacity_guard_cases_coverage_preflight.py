from __future__ import annotations
from capacity_guard_cases_fixture_alias_fixture import FixtureAliasFixture
import contextlib
import os
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable, Iterator
from types import SimpleNamespace
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class CoveragePreflightCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    @unittest.skipIf(os.name == "nt", "POSIX symlink rejection fixture")
    def test_coverage_preflight_rejects_unknown_escape_and_protected_alias_destinations(self) -> None:
        from cargo_capacity_guard import coverage_cleanup_preflight
        with self.fixture() as (root, _args, environment):
            target = root / "target"
            selected = target / "llvm-cov-target"
            selected.mkdir()
            (selected / "unknown").symlink_to(root / "outside", target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError, "symlink"):
                coverage_cleanup_preflight(root, target, selected, [str(root / "consumer")])
        for protected_kind in ("alias", "destination"):
            with self.subTest(protected_kind=protected_kind), self.fixture() as (root, _args, _environment):
                target = root / "target"
                alias, product = FixtureAliasFixture.swiftpm_alias_fixture(
                    target, "apple-cf", coverage_subtarget="llvm-cov-target",
                )
                selected = target / "llvm-cov-target"
                protected = alias if protected_kind == "alias" else product / "libBridge.a"
                with self.assertRaises(RuntimeError):
                    coverage_cleanup_preflight(root, target, selected, [str(protected)])

    @unittest.skipIf(os.name == "nt", "POSIX SwiftPM alias mutation fixture")
    def test_coverage_preflight_rejects_swiftpm_alias_identity_changes(self) -> None:
        from cargo_capacity_guard import coverage_cleanup_preflight
        with self.fixture() as (root, _args, _environment):
            target = root / "target"
            alias, _product = FixtureAliasFixture.swiftpm_alias_fixture(
                target, "coretext-rs", coverage_subtarget="llvm-cov-performance-baseline",
            )
            selected = target / "llvm-cov-performance-baseline"
            original = guard._swiftpm_release_alias_stat
            calls = 0
            def replace_after_locked_scan(path: Path, cargo_target: Path) -> os.stat_result | None:
                nonlocal calls
                result = original(path, cargo_target)
                if path == alias:
                    calls += 1
                    if calls == 2:
                        alias.unlink()
                        alias.symlink_to("out/Products/Release", target_is_directory=True)
                return result
            with patch('capacity_swiftpm._swiftpm_release_alias_stat', side_effect=replace_after_locked_scan):
                with self.assertRaisesRegex(RuntimeError, "alias changed"):
                    coverage_cleanup_preflight(root, target, selected, [str(root / "consumer")])

    def test_coverage_busy_and_lock_failure_do_not_run_child(self) -> None:
        from cargo_capacity_guard import coverage_cleanup_preflight

        @contextlib.contextmanager
        def profile_lock(_target: Path) -> Iterator[object]:
            yield SimpleNamespace(verify=lambda: None)

        cases: tuple[
            tuple[
                str,
                list[list[str]],
                BlockingIOError | Callable[[Path], contextlib.AbstractContextManager[object]],
                str,
            ],
            ...,
        ] = (
            (
                "busy",
                [["pid 123: target in command"]],
                BlockingIOError("held"),
                "coverage cleanup target is in use or inspection is unavailable: pid 123: target in command",
            ),
            (
                "unavailable",
                [["inspection unavailable"]],
                BlockingIOError("held"),
                "coverage cleanup target is in use or inspection is unavailable: inspection unavailable",
            ),
            (
                "became-busy",
                [[], ["pid 456: build target in use"]],
                profile_lock,
                "coverage cleanup target became busy: pid 456: build target in use",
            ),
            ("lock", [[]], BlockingIOError("held"), "coverage cleanup Cargo lock is busy"),
        )
        for kind, busy_results, profile_effect, message in cases:
            with self.subTest(kind=kind), self.fixture() as (root, args, environment), \
                    patch('cargo_capacity_guard_lock.busy_processes', side_effect=busy_results), \
                    patch('cargo_capacity_guard_lock.ProfileLocks', side_effect=profile_effect):
                with self.assertRaisesRegex(RuntimeError, message):
                    coverage_cleanup_preflight(
                        root, root / "target", Path(environment['CARGO_LLVM_COV_TARGET_DIR']), args.protected_ref,
                    )

    def test_coverage_profile_probe_releases_before_child_while_guard_lock_is_held(self) -> None:
        events: list[str] = []
        @contextlib.contextmanager
        def guard(path: Path) -> Iterator[None]:
            events.append("guard-enter")
            yield
            events.append("guard-exit")
        class Probe:
            def __init__(self, target: Path) -> None:
                pass
            def __enter__(self) -> Probe:
                events.append("probe-enter")
                return self
            def verify(self) -> None:
                events.append("probe-verify")
            def __exit__(self, *args: object) -> None:
                events.append("probe-exit")
        def worker() -> None:
            self.assertEqual(events[-1], "probe-exit")
            events.append("child")
        with self.fixture() as (root, args, environment), \
                patch('cargo_capacity_guard_lock.GuardLock', side_effect=guard), \
                patch('cargo_capacity_guard_lock.ProfileLocks', Probe):
            self.assertEqual(self.execute(root, args, environment, worker=worker), 0)
        self.assertEqual(events, ["guard-enter", "probe-enter", "probe-verify", "probe-exit", "child", "guard-exit"])

    def test_coverage_reference_mutation_is_rejected_before_worker(self) -> None:
        from cargo_capacity_guard import _coverage_stamp
        with self.fixture() as (root, args, environment):
            reference = Path(args.protected_ref[0])
            observed = 0
            def mutate(path: Path, regular: bool = False) -> tuple[int, int, int, int, int, int]:
                nonlocal observed
                if path == reference:
                    observed += 1
                    if observed == 2:
                        reference.write_bytes(b"changed-consumer")
                return _coverage_stamp(path, regular)
            with patch('capacity_coverage_storage._coverage_stamp', side_effect=mutate):
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    self.execute(root, args, environment)
            self.assert_no_worker()

    def test_general_command_does_not_read_coverage_scalar_environment(self) -> None:
        with self.fixture() as (root, args, environment):
            args.coverage_domain = None
            args.command = ["owned-child"]
            environment["CARGO_CAPACITY_EXPECTED_STATE_SHA256"] = "invalid"
            self.assertEqual(self.execute(root, args, environment), 0)
            self.assertEqual(self.calls, [["owned-child"]])
