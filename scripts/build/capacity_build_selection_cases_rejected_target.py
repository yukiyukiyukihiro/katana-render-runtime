from __future__ import annotations
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch
import cargo_capacity_guard as guard
import capacity_build_selection_cases_build_selection_fixture


class RejectedTargetCases(capacity_build_selection_cases_build_selection_fixture.BuildSelectionFixture):
    def test_absent_target_selection_is_host(self) -> None:
        guard.validate_build_selection(self.root, self.environment)

    def test_environment_target_and_empty_value_are_rejected(self) -> None:
        for value in ("aarch64-apple-darwin", ""):
            self.environment["CARGO_BUILD_TARGET"] = value
            self.rejected()

    def test_workspace_target_config_is_rejected(self) -> None:
        self.config(self.root / ".cargo", '[build]\ntarget="aarch64-apple-darwin"\n')
        self.rejected()

    def test_ancestor_target_config_is_rejected(self) -> None:
        self.config(self.root.parent / ".cargo", '[build]\ntarget="aarch64-apple-darwin"\n')
        self.rejected()

    def test_cargo_home_target_config_is_rejected(self) -> None:
        self.config(self.home, '[build]\ntarget="aarch64-apple-darwin"\n')
        self.rejected()

    def test_multi_target_and_custom_target_are_rejected(self) -> None:
        for value in ('["aarch64-apple-darwin", "x86_64-apple-darwin"]', '"targets/custom.json"'):
            self.config(self.root / ".cargo", '[build]\ntarget=' + value + '\n')
            self.rejected()

    def test_config_include_is_unknown_and_rejected(self) -> None:
        self.config(self.root / ".cargo", 'include=["other.toml"]\n')
        self.rejected()

    def test_invalid_config_is_rejected(self) -> None:
        self.config(self.root / ".cargo", '[build\n')
        self.rejected()

    def test_read_failure_is_rejected(self) -> None:
        self.config(self.home, '[build]\njobs=1\n')
        with patch.object(Path, "read_text", side_effect=OSError("unreadable")):
            self.rejected()

    def test_relative_cargo_home_is_rejected(self) -> None:
        self.environment["CARGO_HOME"] = "relative"
        self.rejected()

    def test_legacy_config_takes_precedence_over_toml(self) -> None:
        self.config(self.home, '[build]\njobs=1\n', "config")
        ignored = self.config(self.home, '[build]\ntarget="aarch64-apple-darwin"\n')
        self.assertNotIn(ignored, guard.cargo_configuration_paths(self.root, self.environment))
        guard.validate_build_selection(self.root, self.environment)

    def test_known_split_directory_and_target_specific_flags_are_admitted(self) -> None:
        self.config(self.root / ".cargo", '[build]\nbuild-dir="target/build"\n'
                    '[target.aarch64-apple-darwin]\nrustflags=["-Copt-level=1"]\n')
        guard.validate_build_selection(self.root, self.environment)

    def test_shared_parser_restores_module_search_path(self) -> None:
        self.config(self.home, '[build]\njobs=1\n')
        original = list(sys.path)
        guard.validate_build_selection(self.root, self.environment)
        self.assertEqual(sys.path, original)

    def test_foreign_cached_parser_is_rejected_before_calling_it(self) -> None:
        self.config(self.home, '[build]\njobs=1\n')
        foreign = ModuleType("toml_loader")
        foreign.__dict__["load_toml_parser"] = lambda: self.fail("foreign parser called")
        with patch.dict(sys.modules, {"toml_loader": foreign}):
            self.rejected()

    def test_foreign_lazy_cache_is_rejected_without_attribute_hooks(self) -> None:
        self.config(self.home, '[build]\njobs=1\n')
        calls: list[str] = []
        foreign = ModuleType("toml_loader")

        def attribute(name: str) -> object:
            calls.append(name)
            raise AttributeError(name)

        foreign.__dict__["__getattr__"] = attribute
        original = list(sys.path)
        with patch.dict(sys.modules, {"toml_loader": foreign}):
            self.rejected()
        self.assertEqual(calls, [])
        self.assertEqual(sys.path, original)

    def test_cli_selection_and_release_clusters_are_rejected(self) -> None:
        for option in ("--target=aarch64-apple-darwin", "--target", "--profile=custom",
                       "--config=build.target=host-tuple", "--manifest-path=other/Cargo.toml",
                       "-Cother", "-qr", "-rq"):
            with self.subTest(option=option), self.assertRaises(RuntimeError):
                guard.validate_build_profile("debug", ["cargo", "build", option])

    def test_existing_standard_debug_and_release_commands_are_admitted(self) -> None:
        for profile, command in (("debug", ["rtk", "cargo", "build", "--locked", "-p", "consumer"]),
                                 ("debug", ["rtk", "proxy", "cargo", "build"]),
                                 ("release", ["cargo", "build", "--release"]),
                                 ("release", ["cargo", "build", "-r"])):
            guard.validate_build_profile(profile, command)

    def test_unknown_target_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        self.environment["CARGO_BUILD_TARGET"] = "aarch64-apple-darwin"
        self.assert_effects_blocked("environment target selection")

    def test_config_target_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        self.config(self.root / ".cargo", '[build]\ntarget="aarch64-apple-darwin"\n')
        self.assert_effects_blocked("configured or unknown target selection")

    def test_cli_target_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        self.assert_effects_blocked("profile/directory/config overrides", ["cargo", "build", "--target=host-tuple"])

    def test_explicit_toolchain_rejected_across_supported_prefixes_and_argument_scope(self) -> None:
        for prefix in (["cargo"], ["rtk", "cargo"], ["rtk", "proxy", "cargo"], ["/usr/bin/cargo"]):
            for arguments in (["+nightly", "build"], ["build", "+nightly"]):
                with self.subTest(prefix=prefix, arguments=arguments), self.assertRaises(RuntimeError):
                    guard.validate_build_profile("debug", [*prefix, *arguments])

    def test_unstable_options_rejected_in_all_argument_positions_and_forms(self) -> None:
        for prefix in (["cargo"], ["rtk", "cargo"], ["rtk", "proxy", "cargo"]):
            for options in (["-Zbuild-dir"], ["-Z", "build-dir"], ["-Z=build-dir"], ["-qZbuild-dir"]):
                for arguments in ([*options, "build"], ["build", *options]):
                    with self.subTest(prefix=prefix, arguments=arguments), self.assertRaises(RuntimeError):
                        guard.validate_build_profile("debug", [*prefix, *arguments])

    def test_toolchain_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        for prefix in (["cargo"], ["rtk", "cargo"], ["rtk", "proxy", "cargo"]):
            self.assert_effects_blocked("toolchain or unstable options", [*prefix, "+nightly", "build"])

    def test_unstable_option_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        for prefix in (["cargo"], ["rtk", "cargo"], ["rtk", "proxy", "cargo"]):
            self.assert_effects_blocked("toolchain or unstable options", [*prefix, "build", "-Zbuild-dir"])

    def test_nonempty_unstable_config_is_rejected(self) -> None:
        for setting in ('build-dir-new-layout=true', 'fine-grain-locking=true', 'unknown-setting=false'):
            self.config(self.root / ".cargo", '[unstable]\n' + setting + '\n')
            self.rejected()

    def test_empty_unstable_config_is_admitted(self) -> None:
        self.config(self.root / ".cargo", '[unstable]\n')
        guard.validate_build_selection(self.root, self.environment)

    def test_unstable_config_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        self.config(self.root / ".cargo", '[unstable]\nbuild-dir-new-layout=true\n')
        self.assert_effects_blocked("unstable Cargo configuration")
