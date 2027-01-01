from __future__ import annotations
import json
import cargo_capacity_guard_state as state_schema
import capacity_schema_cases_capacity_state_schema_fixture


class PolicyReferenceCases(capacity_schema_cases_capacity_state_schema_fixture.CapacityStateSchemaFixture):
    def test_rejects_policy_digest_change_after_reference_state_creation(self) -> None:
        policy_path = self.write_policy()
        reference_state = state_schema.create_repository_reference(self.root, self.target)
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        policy_path.write_text(json.dumps(policy, sort_keys=True, indent=2), encoding="utf-8")
        with self.assertRaises(ValueError):
            state_schema.validate_state(reference_state, self.root, self.target)

    def test_rejects_noncanonical_target_paths_and_symlinks(self) -> None:
        with self.assertRaises(ValueError):
            state_schema.create_runner_measurement(
                self.root, self.root / "sub" / ".." / "target", 100, 123.0
            )
        link = self.root / "target-link"
        link.symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(ValueError):
            state_schema.create_runner_measurement(self.root, link, 100, 123.0)

    def test_rejects_actual_target_symlink_and_root_ancestor_symlink(self) -> None:
        external_target = self.root / "external-target"
        external_target.mkdir()
        self.target.rmdir()
        self.target.symlink_to(external_target, target_is_directory=True)
        with self.assertRaises(ValueError):
            state_schema.create_runner_measurement(self.root, self.target, 100, 123.0)

        self.target.unlink()
        self.target.mkdir()
        root_alias = self.root.parent / "repo-alias"
        root_alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            state_schema.create_runner_measurement(root_alias, root_alias / "target", 100, 123.0)

    def test_rejects_symlinked_reference_policy(self) -> None:
        path = self.write_policy()
        alternate = path.with_name("alternate.json")
        path.replace(alternate)
        path.symlink_to(alternate)
        with self.assertRaises(ValueError):
            state_schema.create_repository_reference(self.root, self.target)
