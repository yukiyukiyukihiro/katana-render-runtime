from __future__ import annotations
import subprocess
import pre_push_head_guard as subject
from verify_push_issue import ContractViolation
from head_guard_cases_fixture import HeadGuardFixtureBase


class HeadGuardCheckoutTest(HeadGuardFixtureBase):
    def test_rejects_eol_input_attribute(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text eol=input\n")
        self.git("add", ".gitattributes")
        self.commit("declare input line endings")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_manual_crlf_when_core_eol_is_lf(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text\n")
        self.git("add", ".gitattributes")
        self.commit("mark text with LF checkout")
        self.git("config", "core.eol", "lf")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_worktree_matching_a_replaced_head_blob(self) -> None:
        blob = self.git("rev-parse", "HEAD:tracked.txt")
        replacement_result = subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=self.repository,
            input=b"good\n",
            check=True,
            capture_output=True,
            text=False,
        )
        replacement = replacement_result.stdout.decode("ascii").strip()
        self.git("replace", blob, replacement)
        (self.repository / "tracked.txt").write_text("good\n", encoding="utf-8")
        self.assertEqual(self.git("cat-file", "blob", blob), "good")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(self.update(), self.head, self.repository)

    def test_rejects_explicit_other_commit_before_quality_check(self) -> None:
        (self.repository / "tracked.txt").write_text("second\n", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "second",
        )
        other_head = self.git("rev-parse", "HEAD")

        with self.assertRaisesRegex(ContractViolation, "review対象HEADと異なります"):
            subject.validate_push_head(
                self.update(local_ref=other_head, local_sha=other_head),
                self.head,
                self.repository,
            )

    def test_rejects_checkout_move_during_quality_check(self) -> None:
        (self.repository / "tracked.txt").write_text("second\n", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "second",
        )

        with self.assertRaisesRegex(ContractViolation, "checkout HEADが変わりました"):
            subject.validate_push_head(
                self.update(local_sha=self.head), self.head, self.repository
            )

    def test_deletion_and_tag_updates_keep_existing_semantics(self) -> None:
        (self.repository / "tracked.txt").write_text("dirty\n", encoding="utf-8")
        deletion = f"(delete) {'0' * 40} refs/heads/topic {self.head}\n"
        tag = self.update(remote_ref="refs/tags/v0.0.1", local_ref=self.head)
        subject.validate_push_head(deletion + tag, self.head, self.repository)

    def test_malformed_updates_fail_closed(self) -> None:
        with self.assertRaises(ContractViolation):
            subject.validate_push_head(
                "refs/heads/topic malformed\n", self.head, self.repository
            )
