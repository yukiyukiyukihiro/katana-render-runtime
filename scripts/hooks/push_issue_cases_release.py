from __future__ import annotations
import os
import subprocess
import tomllib
from pathlib import Path
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueReleaseTest(PushIssueIssueFixtureBase):
    def test_release_branch_accepts_the_complete_issue_set_without_per_commit_refs(self) -> None:
        issues = {64: self.issue(64), 65: self.issue(65)}
        subject.validate_contract(
            branch="release/v0.4.22",
            default_branch="master",
            repository="HiroyukiFuruno/katana-render-runtime",
            commit_messages=[
                "release: prepare v0.4.22\n\nRefs #64 #65",
                "fix: apply release review feedback",
            ],
            changed_paths=["scripts/hooks/pre-push.sh"],
            issue_loader=issues.get,
        )

    def test_release_branch_recognition_matches_stable_version_grammar(self) -> None:
        cases = (
            ("release/v0.4.22", True),
            ("release/v10.20.300", True),
            ("release/v0.0.0", True),
            ("release/v00.4.22", False),
            ("release/v0.04.22", False),
            ("release/v0.4.00022", False),
            ("release/v00.04.00022", False),
            ("release/v1.2", False),
            ("release/v1.2.3-rc1", False),
            ("release/vfeature", False),
            ("release/v1.2.3/extra", False),
            ("prefix/release/v1.2.3", False),
            ("release/v1.2.3\n", False),
        )
        for branch, expected in cases:
            with self.subTest(branch=branch):
                self.assertEqual(subject.is_release_branch(branch), expected)

    def test_release_branch_recognition_matches_the_real_release_resolver(self) -> None:
        repository_root = Path(__file__).resolve().parents[2]
        cargo_manifest = repository_root / "Cargo.toml"
        cargo_version = tomllib.loads(cargo_manifest.read_text())["workspace"]["package"]["version"]
        version_parts = cargo_version.split(".")
        canonical_branch = f"release/v{cargo_version}"
        child_environment = os.environ.copy()
        child_environment.pop("GITHUB_OUTPUT", None)

        def resolve(branch: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [
                    "bash",
                    "scripts/release/resolve-release-version.sh",
                    "pull_request",
                    "",
                    branch,
                ],
                cwd=repository_root,
                capture_output=True,
                check=False,
                env=child_environment,
                text=True,
            )

        with self.subTest(branch=canonical_branch):
            self.assertTrue(subject.is_release_branch(canonical_branch))
            result = resolve(canonical_branch)
            self.assertEqual(result.returncode, 0, result.stderr)

        for index, component in enumerate(version_parts):
            noncanonical_parts = version_parts.copy()
            noncanonical_parts[index] = f"0{component}"
            branch = f"release/v{'.'.join(noncanonical_parts)}"
            with self.subTest(branch=branch):
                self.assertFalse(subject.is_release_branch(branch))
                result = resolve(branch)
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_release_branch_requires_an_issue_somewhere_in_its_range(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "commit範囲"):
            self.validate(
                branch="release/v0.4.22",
                messages=["release: v0.4.22", "fix: review feedback"],
            )

    def test_foreign_repository_issue_does_not_satisfy_the_contract(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "Issue参照"):
            self.validate(
                messages=[
                    "feat: wrong issue\n\n"
                    "Refs https://github.com/example/other/issues/64"
                ]
            )

    def test_referenced_issue_must_be_open(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "OPEN"):
            self.validate(issue=self.issue(state="CLOSED"))

    def test_release_branch_rejects_closed_issue(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "OPEN"):
            self.validate(
                branch="release/v0.4.21",
                changed_paths=["Cargo.lock"],
                issue=self.issue(state="CLOSED"),
            )

    def test_closed_release_reference_is_rejected_when_its_commit_is_active(self) -> None:
        closed = self.issue(64, state="CLOSED")
        with self.assertRaisesRegex(subject.ContractViolation, "重複"):
            subject._effective_release_issue_numbers(
                repository="HiroyukiFuruno/katana-render-runtime",
                references_by_commit=[("a" * 40, {64})],
                net_paths=["src/active.rs"],
                issue_loader=lambda _number: closed,
                commit_paths=lambda _sha: ["src/active.rs"],
                commit_surviving_paths=lambda _sha, paths: paths,
            )

    def test_genuinely_obsolete_closed_release_reference_is_accepted(self) -> None:
        closed = self.issue(64, state="CLOSED")
        result = subject._effective_release_issue_numbers(
            repository="HiroyukiFuruno/katana-render-runtime",
            references_by_commit=[("a" * 40, {64})],
            net_paths=["src/current.rs"],
            issue_loader=lambda _number: closed,
            commit_paths=lambda _sha: ["old/removed-workflow.yml"],
            commit_surviving_paths=lambda _sha, _paths: [],
        )
        self.assertEqual(result, set())
