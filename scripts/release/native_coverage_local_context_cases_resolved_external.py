from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
import native_coverage_local_context as local_context
import native_coverage_local_context_cases_local_coverage_context_fixture


class ResolvedExternalCases(native_coverage_local_context_cases_local_coverage_context_fixture.LocalCoverageContextFixture):
    def test_cargo_metadata_commands_cover_exact_host_domains_offline(self) -> None:
        with TemporaryDirectory() as temporary:
            repo = Path(temporary)
            commands = local_context._cargo_metadata_commands(repo, "aarch64-apple-darwin")
        self.assertEqual([label for label, _ in commands], [
            "root", "performance-baseline", "performance-candidate",
        ])
        for _, argv in commands:
            self.assertIn("--locked", argv)
            self.assertIn("--offline", argv)
            self.assertIn("--filter-platform", argv)
            self.assertIn("aarch64-apple-darwin", argv)
        self.assertIn("--all-features", commands[0][1])
        self.assertEqual(commands[1][1][-2:], ["--features", "baseline"])
        self.assertEqual(commands[2][1][-2:], ["--features", "candidate"])

    def test_resolved_external_crate_bytes_change_resource_identity(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            package_root = root / "registry" / "fixture-1.0.0"
            (repo / "crates").mkdir(parents=True)
            (package_root / "src").mkdir(parents=True)
            (package_root / "Cargo.toml").write_text("[package]\nname='fixture'\nversion='1.0.0'\n")
            source = package_root / "src" / "lib.rs"
            source.write_bytes(b"pub const VALUE: u8 = 1;\n")
            package_id = "registry+https://github.com/rust-lang/crates.io-index#fixture@1.0.0"
            metadata: dict[str, object] = {
                "packages": [{"id": package_id, "name": "fixture", "version": "1.0.0",
                              "source": "registry+https://github.com/rust-lang/crates.io-index",
                              "manifest_path": str(package_root / "Cargo.toml")}],
                "resolve": {"nodes": [{"id": package_id, "features": [], "deps": []}]},
            }
            before: dict[str, dict[str, object]] = {}
            local_context._record_cargo_metadata(repo, "root", metadata, before, {})
            source.write_bytes(b"pub const VALUE: u8 = 2;\n")
            after: dict[str, dict[str, object]] = {}
            local_context._record_cargo_metadata(repo, "root", metadata, after, {})
        self.assertNotEqual(before, after)

    def test_duplicate_package_ids_fail_closed(self) -> None:
        with TemporaryDirectory() as temporary:
            repo = Path(temporary) / "repo"
            package_root = Path(temporary) / "registry" / "fixture-1.0.0"
            repo.mkdir()
            package_root.mkdir(parents=True)
            manifest = package_root / "Cargo.toml"
            manifest.write_text("[package]\nname='fixture'\nversion='1.0.0'\n")
            package = {"id": "fixture-id", "name": "fixture", "version": "1.0.0",
                       "source": "registry+https://example.invalid#index",
                       "manifest_path": str(manifest)}
            metadata: dict[str, object] = {
                "packages": [package, dict(package)],
                "resolve": {"nodes": [{"id": "fixture-id", "features": [], "deps": []}]},
            }
            with self.assertRaisesRegex(local_context.LocalCoverageContextError,
                                        "cargo_dependency_graph_invalid"):
                local_context._record_cargo_metadata(repo, "root", metadata, {}, {})

    def test_symlinked_resolved_package_root_fails_closed(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            package_root = root / "registry" / "fixture-1.0.0"
            alias_root = root / "registry" / "alias"
            repo.mkdir()
            package_root.mkdir(parents=True)
            manifest = package_root / "Cargo.toml"
            manifest.write_text("[package]\nname='fixture'\nversion='1.0.0'\n")
            alias_root.symlink_to(package_root, target_is_directory=True)
            package_id = "registry+https://example.invalid#index#fixture@1.0.0"
            metadata: dict[str, object] = {
                "packages": [{"id": package_id, "name": "fixture", "version": "1.0.0",
                              "source": "registry+https://example.invalid#index",
                              "manifest_path": str(alias_root / "Cargo.toml")}],
                "resolve": {"nodes": [{"id": package_id, "features": [], "deps": []}]},
            }
            with self.assertRaisesRegex(local_context.LocalCoverageContextError,
                                        "cargo_dependency_source_symlink"):
                local_context._record_cargo_metadata(repo, "root", metadata, {}, {})

    def test_nonresolved_external_crate_does_not_change_resource_identity(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            selected = root / "registry" / "selected-1.0.0"
            unrelated = root / "registry" / "unrelated-1.0.0"
            (repo / "crates").mkdir(parents=True)
            for package_root, name in ((selected, "selected"), (unrelated, "unrelated")):
                (package_root / "src").mkdir(parents=True)
                (package_root / "Cargo.toml").write_text(
                    f"[package]\nname='{name}'\nversion='1.0.0'\n")
                (package_root / "src" / "lib.rs").write_text(f"pub const NAME: &str = '{name}';\n")
            selected_id = "registry+https://example.invalid#index#selected@1.0.0"
            unrelated_id = "registry+https://example.invalid#index#unrelated@1.0.0"
            metadata: dict[str, object] = {
                "packages": [
                    {"id": selected_id, "name": "selected", "version": "1.0.0",
                     "source": "registry+https://example.invalid#index",
                     "manifest_path": str(selected / "Cargo.toml")},
                    {"id": unrelated_id, "name": "unrelated", "version": "1.0.0",
                     "source": "registry+https://example.invalid#index",
                     "manifest_path": str(unrelated / "Cargo.toml")},
                ],
                "resolve": {"nodes": [{"id": selected_id, "features": [], "deps": []}]},
            }
            before: dict[str, dict[str, object]] = {}
            local_context._record_cargo_metadata(repo, "root", metadata, before, {})
            (unrelated / "src" / "lib.rs").write_text("changed but not selected\n")
            after: dict[str, dict[str, object]] = {}
            local_context._record_cargo_metadata(repo, "root", metadata, after, {})
        self.assertEqual(before, after)
