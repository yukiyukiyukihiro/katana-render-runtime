from __future__ import annotations
import argparse
import contextlib
import io
import os
import subprocess
import tempfile
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from typing import Literal
from cargo_capacity_guard import (
    run as run_guard,
)
from cargo_capacity_guard_lock import (
    EvictionReport,
    ProfileLocks,
    evict_artifacts,
)
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership
import capacity_guard_cases_fixture_admission_fixture


class IncrementalRunFixture(capacity_guard_cases_fixture_admission_fixture.FixtureAdmissionFixture):
    def _run_incomplete_admission_mode(
        self, mode: Literal["root-check", "native", "retained", "library-alias",
                            "library-alias-metadata-only", "library-alias-archives-only"],
    ) -> tuple[int, int, int | None, bytes, tuple[bool, bool] | None, tuple[str, ...]]:
        with tempfile.TemporaryDirectory() as directory:
            root, target, state, protected = self._admission_mode_fixture(directory)
            profile = target / "debug"
            profile.mkdir()
            native = mode == "native"
            retained = mode in {"native", "retained", "library-alias", "library-alias-metadata-only",
                                "library-alias-archives-only"}
            alias_enabled = mode in {"library-alias", "library-alias-metadata-only", "library-alias-archives-only"}
            metadata_only = mode == "library-alias-metadata-only"
            archives_only = mode == "library-alias-archives-only"
            command = (["owned-root-check-child"] if mode == "root-check"
                       else ["cargo", "build", "-p", "katana-render-runtime-cli"] if alias_enabled
                       else ["cargo", "build"])
            args = argparse.Namespace(
                target=str(target), target_dir=None, state=str(state), factor=2.0,
                dry_run=False, print_json=True, protected_ref=[str(protected)],
                retain_profile=[], retain_build_profile="debug" if retained else None,
                coverage_domain=None, check_domain="root" if mode == "root-check" else None,
                expected_state_sha256=None, command=command, library_alias_cache=alias_enabled,
                library_alias_cache_metadata_only=metadata_only,
                library_alias_cache_archives_only=archives_only,
            )
            metadata = {"target_directory": str(target), "build_directory": str(target)}
            admission = SimpleNamespace(state=state, state_sha256=None, protected=[str(protected)])
            alias = LibraryAliasOwnership(root, target, frozenset(), frozenset(), lambda: None)
            child: subprocess.CompletedProcess[object] = subprocess.CompletedProcess(command, 0)
            classifier_modes: list[tuple[bool, bool]] = []

            def classify_alias(*_args: object, **kwargs: object) -> LibraryAliasOwnership:
                classifier_modes.append((bool(kwargs["metadata_only"]), bool(kwargs["archives_only"])))
                return alias

            def resolve(*values: object, **_options: object) -> Path:
                if mode == "root-check" and isinstance(values[4], dict):
                    values[4].update(metadata)
                return target

            with contextlib.ExitStack() as stack:
                stack.enter_context(patch('capacity_values._root', return_value=root))
                stack.enter_context(patch('capacity_target.resolve_target', side_effect=resolve))
                stack.enter_context(patch('capacity_baseline.inspect',
                                         return_value=self._incomplete_admission_report(target)))
                stack.enter_context(patch('cargo_capacity_guard_lock.busy_processes', return_value=[]))
                stack.enter_context(patch('capacity_swiftpm.size_bytes', return_value=150))
                evict = stack.enter_context(patch('cargo_capacity_guard_lock.evict_artifacts',
                                                  return_value=(0, {"scope": "test"})))
                worker = stack.enter_context(patch('subprocess.run', return_value=child))
                environment = ({"KRR_NATIVE_CLI_GUARD_REQUEST": "request.json",
                                "KRR_NATIVE_CLI_GUARD_REQUEST_SHA256": "request-sha"}
                               if native else {"RUSTFLAGS": "-D warnings"} if alias_enabled else {})
                stack.enter_context(patch.dict(os.environ, environment, clear=True))
                if mode == "root-check":
                    stack.enter_context(patch('capacity_check_domain.check_domain_selection',
                                              return_value=(metadata, lambda: None)))
                profile_lookup = None
                if retained or mode == "root-check":
                    stack.enter_context(patch('capacity_build_profile.validate_build_profile'))
                    stack.enter_context(patch('capacity_build_profile.validate_build_selection'))
                    stack.enter_context(patch('capacity_build_profile.validate_build_executable'))
                    profile_lookup = stack.enter_context(patch(
                        'capacity_build_profile.current_build_profiles', return_value=(profile,)
                    ))
                if retained:
                    stack.enter_context(patch('capacity_cleanup_policy.selected_package_cleanup',
                                              return_value=([], None)))
                if native:
                    stack.enter_context(patch('cargo_capacity_guard_native_cli_observation.validate_request',
                                              return_value=admission))
                    stack.enter_context(patch('cargo_capacity_guard_native_cli_observation.validate_capacity_report'))
                if alias_enabled:
                    stack.enter_context(patch('shutil.which', return_value="/usr/bin/cargo"))
                    stack.enter_context(patch('cargo_capacity_guard_library_alias_ownership.create_library_alias_ownership',
                                              side_effect=classify_alias))
                with contextlib.redirect_stdout(io.StringIO()):
                    result = run_guard(args)
            evict_goal = evict.call_args.args[1] if evict.call_args else None
            classifier_mode = classifier_modes[0] if classifier_modes else None
            retained_paths = tuple(str(path) for path in (
                evict.call_args.kwargs.get("retained_profiles", ()) if evict.call_args else ()
            ))
            if profile_lookup is not None:
                self.assertEqual(profile_lookup.call_count, 1)
                self.assertEqual(profile_lookup.call_args.args[2], "debug")
            return result, worker.call_count, evict_goal, protected.read_bytes(), classifier_mode, retained_paths

    def incremental_fixture(
        self, directory: str,
    ) -> tuple[Path, Path, Path, Path, Path, Path]:
        target, profile, fp, artifact = self.artifact_fixture(directory)
        session = profile / 'incremental/fixture-abc/s-owned-0-cache'
        session.mkdir(parents=True)
        cache = session / 'dep-graph.bin'
        cache.write_bytes(b'cache' * 2048)
        for name in ['query-cache.bin', 'work-products.bin']:
            (session / name).write_bytes(b'index' * 2048)
        obj = session / 'product.o'
        obj.write_bytes(b'object' * 2048)
        return target, profile, fp, artifact, cache, obj

    def incremental_evict(
        self, target: Path, protected: tuple[Path, ...] | list[Path] = (), dry_run: bool = False,
    ) -> tuple[int, EvictionReport]:
        with ProfileLocks(target) as epoch:
            return evict_artifacts(target, 1, self.measured_size(target), dry_run,
                                   [target / 'debug/app', *protected], epoch,
                                   incremental_prefixes=['fixture-'])

    @staticmethod
    def rust_base36(value: int, width: int) -> str:
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"
        result = ""
        while value:
            value, remainder = divmod(value, 36)
            result = digits[remainder] + result
        return result.rjust(width, "0")
