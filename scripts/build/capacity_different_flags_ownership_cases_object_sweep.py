from __future__ import annotations
import json
import os
from unittest.mock import patch
from cargo_capacity_guard_different_flags_ownership import (
    create_different_flags_ownership,
)
from cargo_capacity_guard_library_alias_ownership import _checked_sweep_paths
import capacity_different_flags_ownership_cases_different_flags_ownership_fixture


class ObjectSweepCases(capacity_different_flags_ownership_cases_different_flags_ownership_fixture.DifferentFlagsOwnershipFixture):
    def test_standard_object_requires_exact_selected_library_fingerprint_and_sweep(self) -> None:
        object_path = self.deps / ("demo-" + "1" * 16 + ".old.rcgu.o")
        object_path.write_bytes(b"object input")
        proof = self.proof(sweep=self.sweep | {object_path, self.protected})
        self.assertIn(object_path, proof.standalone_objects)
        self.assertNotIn(object_path, proof.anchors)
        self.assertNotIn(self.protected, proof.anchors)
        self.assertNotIn(self.protected, proof.standalone_objects)
        self.assertNotIn(object_path, self.proof().standalone_objects)
        with self.assertRaisesRegex(RuntimeError, "compiler identity is ambiguous"):
            self.proof(cargo=self.cargo - {self.standard, self.standard_metadata_fingerprint},
                       sweep=self.sweep | {object_path})

    def test_standalone_object_does_not_expand_binary_or_wrong_hash_ownership(self) -> None:
        correct = self.deps / ("demo-" + "1" * 16 + ".old.rcgu.o")
        wrong = self.deps / ("demo-" + "3" * 16 + ".old.rcgu.o")
        for path in (correct, wrong):
            path.write_bytes(b"object input")
        proof = self.proof(sweep=self.sweep | {correct, wrong})
        self.assertIn(correct, proof.standalone_objects)
        self.assertNotIn(wrong, proof.standalone_objects)
        self.metadata = {"packages": [{"name": "demo", "manifest_path": str(self.manifest),
            "targets": [{"name": "demo", "kind": ["bin"], "src_path": str(self.source)}]}]}
        with self.assertRaisesRegex(RuntimeError, "compiler identity is ambiguous"):
            self.proof(sweep=self.sweep | {correct})

    def test_standalone_object_current_compiler_join_rejects_obsolete_or_unknown_json(self) -> None:
        object_path = self.deps / ("demo-" + "1" * 16 + ".old.rcgu.o")
        object_path.write_bytes(b"object input")
        with patch.dict(os.environ, {"RUSTFLAGS": "-D warnings"}):
            proof = create_different_flags_ownership(self.root, self.target, self.metadata,
                self.cargo, self.sweep | {object_path}, lambda: None, frozenset({object_path}))
        self.assertNotIn(object_path, proof.standalone_objects)
        proof = self.proof(sweep=self.sweep | {object_path})
        extra = self.standard.parent / "unknown.json"
        extra.write_text("{}")
        self.assertNotIn(object_path, self.proof(sweep=self.sweep | {object_path}).standalone_objects)
        with self.assertRaisesRegex(RuntimeError, "JSON inventory"):
            proof.verify()

    def test_sweep_current_join_requires_complete_toolchain_profile_framing(self) -> None:
        banner = '[INFO] Using specified installed toolchains: ["selected"]'
        root = f'[DEBUG] cleaning: {json.dumps(str(self.target))} with remove_not_built_with'
        profile = f'[DEBUG] cleaning: {json.dumps(str(self.profile))} with remove_not_built_with_in_a_profile'
        raw = "\n".join((banner, root, profile))
        self.assertEqual(_checked_sweep_paths(raw, self.target, "selected"), frozenset())
        for invalid in (raw + "\n[ERROR] lookup failed", raw + "\n[WARN] lookup failed",
                        "\n".join((root, profile)), "\n".join((banner, root))):
            with self.subTest(raw=invalid), self.assertRaisesRegex(RuntimeError, "classification is incomplete"):
                _checked_sweep_paths(invalid, self.target, "selected")
