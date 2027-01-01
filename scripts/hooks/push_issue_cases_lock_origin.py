from __future__ import annotations
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueLockOriginTest(PushIssueIssueFixtureBase):
    def test_dependency_lockfile_path_elsewhere_does_not_satisfy_lockfile_field(self) -> None:
        body = """## Dependency Update Evidence
- Upstream release: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API migration: no migration required
- Dependency manifests: Cargo.toml
- Lockfiles: other.lock
- Verification: Cargo.lock just check passed
"""
        with self.assertRaisesRegex(subject.ContractViolation, "lockfile"):
            self.validate(
                changed_paths=["Cargo.toml", "Cargo.lock"],
                issue=self.issue(body=body),
            )

    def test_dependency_manifest_evidence_accepts_multiple_exact_paths(self) -> None:
        body = """## Dependency Update Evidence
- Upstream release: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API migration: no migration required
- Dependency manifests: `Cargo.toml`, `package.json`
- Lockfiles: `Cargo.lock`, `package-lock.json`
- Verification: just check passed
"""
        self.validate(
            changed_paths=[
                "Cargo.toml",
                "package.json",
                "Cargo.lock",
                "package-lock.json",
            ],
            issue=self.issue(body=body),
        )

    def test_manifest_path_elsewhere_does_not_satisfy_manifest_evidence(self) -> None:
        body = """## Dependency Update Evidence
- Upstream release: Cargo.toml was updated with serde 2.0.0
- API migration: no migration required
- Dependency manifests: N/A
- Lockfiles: Cargo.lock
- Verification: just check passed
"""
        with self.assertRaisesRegex(subject.ContractViolation, "Cargo.toml"):
            self.validate(
                changed_paths=["Cargo.toml", "Cargo.lock"],
                issue=self.issue(body=body),
            )

    def test_complete_dependency_evidence_satisfies_the_contract(self) -> None:
        body = """## 依存更新証跡
- 上流公開版: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API移行: 互換変更のため移行不要
- 依存manifest: Cargo.toml
- lockfile: Cargo.lock
- 検証証跡: just check 成功
"""
        self.validate(
            changed_paths=["Cargo.toml", "Cargo.lock"],
            issue=self.issue(body=body),
        )

    def test_lockfile_only_transitive_update_accepts_complete_evidence(self) -> None:
        body = """## Dependency Update Evidence
- Upstream release: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API migration: no migration required
- Dependency manifest: Cargo.toml
- Lockfiles: Cargo.lock
- Verification: just check passed
"""
        self.validate(
            changed_paths=["Cargo.lock"],
            issue=self.issue(body=body),
        )

    def test_lockfile_only_update_requires_the_real_origin_manifest(self) -> None:
        for manifest in ("N/A", "n/a", "NA", "na", " ", "package.json"):
            with self.subTest(manifest=manifest):
                body = f"""## Dependency Update Evidence
- Upstream release: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API migration: no migration required
- Dependency manifest: {manifest}
- Lockfiles: Cargo.lock
- Verification: just check passed
"""
                with self.assertRaisesRegex(subject.ContractViolation, "依存manifest"):
                    self.validate(
                        changed_paths=["Cargo.lock"],
                        issue=self.issue(body=body),
                    )

    def test_lockfile_only_update_keeps_real_origin_manifest_case_sensitive(self) -> None:
        body = """## 依存更新証跡
- 上流公開版: serde 2.0.0 https://crates.io/crates/serde/2.0.0
- API移行: 移行不要
- 依存manifest: cargo.toml
- lockfile: Cargo.lock
- 検証証跡: just check 成功
"""
        with self.assertRaisesRegex(subject.ContractViolation, "依存manifest"):
            self.validate(
                changed_paths=["Cargo.lock"],
                issue=self.issue(body=body),
            )
