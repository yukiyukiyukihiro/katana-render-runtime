from __future__ import annotations
from dataclasses import replace
import json
import os
from unittest.mock import patch
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts
import capacity_different_flags_ownership_cases_different_flags_ownership_fixture


class MetadataSweepCases(capacity_different_flags_ownership_cases_different_flags_ownership_fixture.DifferentFlagsOwnershipFixture):
    def test_official_sweep_and_cargo_fingerprint_admit_only_empty_library_and_closed_metadata(self) -> None:
        self.assertEqual(self.groups(), 2)
        self.assertNotIn(self.protected, self.proof().anchors)
        self.assertEqual(self.groups(self.proof(cargo=frozenset({self.standard}))), 0)
        self.assertEqual(self.groups(self.proof(sweep=frozenset())), 0)
        self.assertEqual(self.groups(self.proof(cargo=self.cargo - {self.metadata_cache})), 1)

    def test_nonempty_flags_unknown_roles_and_binaries_are_retained(self) -> None:
        executable = self.deps / ("demo-" + "2" * 16)
        executable.write_bytes(b"keep current executable")
        unknown = self.deps / ("libdemo-" + "2" * 16 + ".unknown")
        unknown.write_bytes(b"unknown")
        proof = self.proof(sweep=self.sweep | {executable, unknown, self.protected})
        self.assertNotIn(executable, proof.anchors)
        self.assertNotIn(unknown, proof.anchors)
        self.assertNotIn(self.protected, proof.anchors)
        self.empty.write_text(json.dumps({"rustflags": ["-C", "opt-level=1"], "rustc": 7, "compile_kind": 0}))
        self.assertEqual(self.groups(), 0)

    def test_standard_metadata_is_opt_in_and_standard_link_outputs_remain_unowned(self) -> None:
        default = self.proof()
        self.assertNotIn(self.standard_metadata, default.anchors)
        enabled = self.proof(include_standard_metadata=True)
        self.assertIn(self.standard_metadata, enabled.anchors)
        self.assertEqual(enabled.anchors[self.standard_metadata].role, "rmeta")
        self.assertNotIn(self.protected, enabled.anchors)
        self.assertNotIn(self.linked_metadata, enabled.anchors)
        self.assertNotIn(self.standard_dylib, enabled.anchors)
        self.assertNotIn(self.standard_metadata, self.proof(
            sweep=self.sweep - {self.standard_metadata}, include_standard_metadata=True
        ).anchors)

        so_fingerprint = self.fingerprint("5" * 16, ["-D", "warnings"])
        so_metadata = self.deps / ("libdemo-" + "5" * 16 + ".rmeta")
        so_metadata.write_bytes(b"metadata paired with a Linux shared object")
        so_path = so_metadata.with_suffix(".so")
        so_path.write_bytes(b"Linux shared object")
        so_proof = self.proof(
            cargo=self.cargo | {so_fingerprint},
            sweep=self.sweep | {so_metadata, so_path},
            include_standard_metadata=True,
        )
        self.assertNotIn(so_metadata, so_proof.anchors)

        standard_object = self.deps / ("demo-" + "1" * 16 + ".old.rcgu.o")
        standard_object.write_bytes(b"standard object")
        nonstandard_fingerprint = self.fingerprint("3" * 16, ["-C", "opt-level=1"])
        nonstandard_metadata = self.deps / ("libdemo-" + "3" * 16 + ".rmeta")
        nonstandard_metadata.write_bytes(b"nonstandard metadata")
        enabled_with_other_roles = self.proof(
            cargo=self.cargo | {nonstandard_fingerprint},
            sweep=self.sweep | {self.protected, standard_object, nonstandard_metadata},
            include_standard_metadata=True,
        )
        self.assertIn(self.standard_metadata, enabled_with_other_roles.anchors)
        self.assertNotIn(self.protected, enabled_with_other_roles.anchors)
        self.assertNotIn(standard_object, enabled_with_other_roles.anchors)
        self.assertNotIn(nonstandard_metadata, enabled_with_other_roles.anchors)

        self.assertEqual(self.groups(enabled), 3)
        value = self.standard_metadata.stat()
        self.assertEqual(self.groups(enabled, protected={(value.st_dev, value.st_ino)}), 2)

        for suffix in (".rlib", ".dylib", ".so"):
            proof = self.proof(include_standard_metadata=True)
            counterpart = self.standard_metadata.with_suffix(suffix)
            counterpart.write_bytes(b"linked output appeared after proof capture")
            with self.subTest(suffix=suffix), self.assertRaisesRegex(
                RuntimeError, "standard metadata linked counterpart appeared"
            ):
                proof.verify()
            counterpart.unlink()

    def test_external_alias_protection_and_unknown_internal_alias_fail_closed(self) -> None:
        value = self.archive.stat()
        self.assertEqual(self.groups(protected={(value.st_dev, value.st_ino)}), 1)
        self.assertEqual(self.groups(references=(self.archive,)), 1)
        os.link(self.archive, self.root / "outside")
        self.assertEqual(self.groups(), 1)
        os.link(self.metadata_alias, self.profile / "unknown-alias")
        self.assertEqual(self.groups(), 0)

    def test_fingerprint_source_or_environment_change_rejects_captured_proof(self) -> None:
        for path in (self.empty, self.standard, self.standard_metadata_fingerprint, self.source, self.manifest):
            proof = self.proof(include_standard_metadata=path in (self.standard, self.standard_metadata_fingerprint))
            before = path.read_bytes()
            path.write_bytes(before + b" ")
            with self.subTest(path=path), self.assertRaisesRegex(RuntimeError, "fingerprint or source changed"):
                proof.verify()
            path.write_bytes(before)
        proof = self.proof()
        with patch.dict(os.environ, {"RUSTFLAGS": ""}), self.assertRaisesRegex(RuntimeError, "environment changed"):
            proof.verify()

    def test_compiler_ambiguity_or_different_current_compiler_is_not_admitted(self) -> None:
        extra = self.fingerprint("3" * 16, ["-D", "warnings"], 8)
        with self.assertRaisesRegex(RuntimeError, "compiler identity is ambiguous"):
            self.proof(cargo=self.cargo | {extra})
        self.empty.write_text(json.dumps({"rustflags": [], "rustc": 9, "compile_kind": 0}))
        self.assertEqual(self.groups(), 0)

    def test_object_role_requires_a_positive_sweep_anchor_and_macro_dylib_requires_metadata_kind(self) -> None:
        object_path = self.deps / ("demo-" + "2" * 16 + ".work.rcgu.o")
        object_path.write_bytes(b"optional compiler object")
        codegen = self.deps / ("demo-" + "2" * 16 + ".demo." + "3" * 16 + "-cgu.00.rcgu.o")
        codegen.write_bytes(b"optional nonincremental compiler object")
        dylib = self.deps / ("libdemo-" + "2" * 16 + ".dylib")
        dylib.write_bytes(b"optional compiler macro")
        proof = self.proof(sweep=self.sweep | {object_path, codegen, dylib})
        self.assertIn(object_path, proof.anchors)
        self.assertIn(codegen, proof.anchors)
        self.assertNotIn(dylib, proof.anchors)
        self.assertNotIn(object_path, self.proof().anchors)
        self.metadata = {"packages": [{"name": "demo", "manifest_path": str(self.manifest),
            "targets": [{"name": "demo", "kind": ["proc-macro"], "src_path": str(self.source)}]}]}
        macro = self.proof(sweep=self.sweep | {dylib})
        self.assertIn(dylib, macro.anchors)
        self.assertNotIn(self.archive, macro.anchors)

    def test_existing_guarded_transaction_counts_union_and_keeps_standard_references(self) -> None:
        different = self.proof()
        proof = LibraryAliasOwnership(self.root, self.target, frozenset(), frozenset(), different.verify,
                                      different_flags=different)
        with ProfileLocks(self.target, proof.verify) as epoch:
            needed = self.archive.stat().st_blocks * 512 + 1
            _, report = evict_artifacts(self.target, 0, needed, True, (self.protected,), epoch,
                retained_profiles=(self.profile,), selected_package_profiles=(self.profile,),
                library_alias_ownership=proof)
        self.assertIn(str(self.archive.relative_to(self.target)), report["candidate_paths"])
        self.assertIn(str(self.metadata_alias.relative_to(self.target)), report["candidate_paths"])
        self.assertEqual(report["deleted_files"], 0)
        self.assertEqual(report["invalidated_profiles"], [])
        self.assertTrue(self.archive.exists())
        self.assertTrue(self.protected.exists())
        self.assertEqual(replace(proof, different_flags=None).different_flags, None)
