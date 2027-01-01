from __future__ import annotations
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueClosedRefsTest(PushIssueIssueFixtureBase):
    def test_closed_release_reference_fails_closed_on_missing_or_truncated_provenance(self) -> None:
        closed = self.issue(64, state="CLOSED")
        path_cases: tuple[list[str], ...] = ([],)
        for paths in path_cases:
            with self.subTest(paths=paths), self.assertRaisesRegex(subject.ContractViolation, "証跡不足"):
                def commit_paths(
                    _sha: str,
                    paths: list[str] = paths,
                ) -> list[str]:
                    return paths

                subject._effective_release_issue_numbers(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    references_by_commit=[("a" * 40, {64})],
                    net_paths=["src/current.rs"],
                    issue_loader=lambda _number: closed,
                    commit_paths=commit_paths,
                    commit_surviving_paths=lambda _sha, _paths: [],
                )
        with self.assertRaisesRegex(subject.ContractViolation, "provenance incomplete"):
            subject._effective_release_issue_numbers(
                repository="HiroyukiFuruno/katana-render-runtime",
                references_by_commit=[("a" * 40, {64})],
                net_paths=["src/current.rs"],
                issue_loader=lambda _number: closed,
                commit_paths=lambda _sha: (_ for _ in ()).throw(
                    subject.ContractViolation("provenance incomplete")
                ),
                commit_surviving_paths=lambda _sha, _paths: [],
            )

    def test_closed_release_reference_intersects_renamed_source_path(self) -> None:
        closed = self.issue(64, state="CLOSED")
        renamed = subject.parse_name_status_paths("R100\0old/name.rs\0new/name.rs\0")
        with self.assertRaisesRegex(subject.ContractViolation, "重複"):
            subject._effective_release_issue_numbers(
                repository="HiroyukiFuruno/katana-render-runtime",
                references_by_commit=[("a" * 40, {64})],
                net_paths=renamed,
                issue_loader=lambda _number: closed,
                commit_paths=lambda _sha: ["old/name.rs"],
                commit_surviving_paths=lambda _sha, paths: paths,
            )

    def test_merge_commit_closed_reference_fails_conservatively(self) -> None:
        closed = self.issue(64, state="CLOSED")
        with self.assertRaisesRegex(subject.ContractViolation, "merge"):
            subject._effective_release_issue_numbers(
                repository="HiroyukiFuruno/katana-render-runtime",
                references_by_commit=[("a" * 40, {64})],
                net_paths=["src/current.rs"],
                issue_loader=lambda _number: closed,
                commit_paths=lambda _sha: (_ for _ in ()).throw(
                    subject.ContractViolation("merge commitのprovenanceを判定できません")
                ),
                commit_surviving_paths=lambda _sha, _paths: [],
            )

    def test_lockfile_only_transitive_update_still_requires_dependency_evidence(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "依存更新証跡"):
            self.validate(changed_paths=["Cargo.lock"])

    def test_renamed_lockfile_requires_dependency_evidence_for_its_old_path(self) -> None:
        changed_paths = subject.parse_name_status_paths(
            "R100\0Cargo.lock\0renamed.txt\0"
        )
        with self.assertRaisesRegex(subject.ContractViolation, "依存更新証跡"):
            self.validate(changed_paths=changed_paths)

    def test_dependency_issue_requires_all_evidence_fields(self) -> None:
        body = """## 依存更新証跡
- 上流公開版: serde 2.0.0
- API移行: 互換変更なし
- 依存manifest: Cargo.toml
- lockfile: Cargo.lock
"""
        with self.assertRaisesRegex(subject.ContractViolation, "検証証跡"):
            self.validate(
                changed_paths=["Cargo.toml", "Cargo.lock"],
                issue=self.issue(body=body),
            )

    def test_dependency_non_path_evidence_rejects_placeholder_only_values(self) -> None:
        fields = (
            (
                "Upstream release",
                "上流公開版",
                "serde 2.0.0 https://crates.io/crates/serde/2.0.0",
            ),
            ("API migration", "API移行", "no migration required"),
            ("Verification", "検証証跡", "just check passed"),
        )
        for index, (label, expected_error, _value) in enumerate(fields):
            for placeholder in ("N/A", "n/a", "NA", "n.a.", "none", "TBD"):
                with self.subTest(label=label, placeholder=placeholder):
                    rendered = list(fields)
                    rendered[index] = (label, expected_error, placeholder)
                    body = "## Dependency Update Evidence\n" + "\n".join(
                        f"- {field_label}: {field_value}" for field_label, _, field_value in rendered
                    ) + "\n- Dependency manifests: Cargo.toml\n- Lockfiles: Cargo.lock\n"
                    with self.assertRaisesRegex(subject.ContractViolation, expected_error):
                        self.validate(
                            changed_paths=["Cargo.toml", "Cargo.lock"],
                            issue=self.issue(body=body),
                        )

    def test_dependency_issue_must_name_changed_contract_files(self) -> None:
        body = """## Dependency Update Evidence
- Upstream release: serde 2.0.0
- API migration: no migration required
- Dependency manifests: package.json
- Lockfiles: bun.lock
- Verification: just check passed
"""
        with self.assertRaisesRegex(subject.ContractViolation, "Cargo.toml"):
            self.validate(
                changed_paths=["Cargo.toml", "Cargo.lock"],
                issue=self.issue(body=body),
            )
