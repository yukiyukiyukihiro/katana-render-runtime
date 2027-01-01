from __future__ import annotations
import argparse
import contextlib
import io
import os
import sys
import unittest
from unittest.mock import patch
import cargo_capacity_guard as guard
from cargo_capacity_guard import (
    run,
    run as run_guard,
)


class LibraryAliasEnvironmentBoundaryUnitCases(unittest.TestCase):
    def test_metadata_only_flag_requires_library_alias_mode_before_guard_setup(self) -> None:
        args = argparse.Namespace(
            command=[], require_capacity=False, library_alias_cache=False,
            library_alias_cache_metadata_only=True,
        )
        with patch('capacity_values._root') as root:
            with self.assertRaisesRegex(RuntimeError, "requires --library-alias-cache"):
                run_guard(args)
            root.assert_not_called()

    def test_archives_only_flag_requires_library_alias_mode_before_guard_setup(self) -> None:
        args = argparse.Namespace(
            command=[], require_capacity=False, library_alias_cache=False,
            library_alias_cache_archives_only=True,
        )
        with patch('capacity_values._root') as root:
            with self.assertRaisesRegex(RuntimeError, "archives-only mode requires --library-alias-cache"):
                run_guard(args)
            root.assert_not_called()

    def test_alias_cache_modes_are_mutually_exclusive_at_cli_boundary(self) -> None:
        argv = ["cargo_capacity_guard", "--library-alias-cache-metadata-only",
                "--library-alias-cache-archives-only"]
        with patch.object(sys, "argv", argv), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                guard.main()
        self.assertEqual(error.exception.code, 2)

    def test_metadata_and_archives_modes_cannot_be_combined_in_direct_namespace(self) -> None:
        args = argparse.Namespace(
            command=[], require_capacity=False, library_alias_cache=True,
            library_alias_cache_metadata_only=True, library_alias_cache_archives_only=True,
        )
        with patch('capacity_values._root') as root:
            with self.assertRaisesRegex(RuntimeError, "mutually exclusive"):
                run_guard(args)
            root.assert_not_called()

    def test_nonstandard_flags_reject_before_metadata_classifiers_or_eviction(self) -> None:
        for flags in (None, "", "-Dwarnings", "-C opt-level=1"):
            environment = {} if flags is None else {"RUSTFLAGS": flags}
            with self.subTest(flags=flags), patch.dict(os.environ, environment, clear=True), \
                    patch('capacity_values._root') as root, \
                    patch('capacity_target.resolve_target') as metadata, \
                    patch('cargo_capacity_guard_library_alias_ownership.create_library_alias_ownership') as classifier, \
                    patch('cargo_capacity_guard_lock.evict_artifacts') as eviction, \
                    patch('subprocess.run') as process:
                with self.assertRaisesRegex(RuntimeError, "standard RUSTFLAGS"):
                    run(argparse.Namespace(library_alias_cache=True))
                for boundary in (root, metadata, classifier, eviction, process):
                    boundary.assert_not_called()

    def test_standard_flags_reach_the_normal_route_and_general_lane_keeps_empty_flags(self) -> None:
        for alias, flags in ((True, "-D warnings"), (False, None), (False, "")):
            environment = {} if flags is None else {"RUSTFLAGS": flags}
            with self.subTest(alias=alias, flags=flags), patch.dict(os.environ, environment, clear=True), \
                    patch('capacity_values._root', side_effect=RuntimeError("normal route reached")) as root:
                with self.assertRaisesRegex(RuntimeError, "normal route reached"):
                    run(argparse.Namespace(library_alias_cache=alias))
                root.assert_called_once_with()
