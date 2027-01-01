from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path
import pre_push_head_guard as subject
from verify_push_issue import ContractViolation


class HeadGuardFixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.repository = Path(self.temporary_directory.name) / "repository"
        self.repository.mkdir()
        self.git("init", "--initial-branch=master")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "core.eol", "lf")
        (self.repository / "tracked.txt").write_bytes(b"first\n")
        self.git("add", "tracked.txt")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "first",
        )
        self.head = self.git("rev-parse", "HEAD")

    def commit(self, message: str) -> None:
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "--quiet",
            "-m",
            message,
        )

    def materialize_fresh_checkout(self) -> str:
        head = self.git("rev-parse", "HEAD")
        self.git("branch", "crlf-source", head)
        self.git("switch", "-c", "crlf-empty")
        self.git("rm", "--quiet", "tracked.txt")
        self.commit("remove tracked source")
        self.git("switch", "--force", "crlf-source")
        self.assert_clean_crlf_checkout(head)
        return head

    def assert_clean_crlf_checkout(self, head: str) -> None:
        committed = subprocess.run(
            ["git", "--no-replace-objects", "show", f"{head}:tracked.txt"],
            cwd=self.repository,
            check=True,
            capture_output=True,
        ).stdout
        self.assertEqual(committed, b"first\n")
        self.assertEqual((self.repository / "tracked.txt").read_bytes(), b"first\r\n")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def commit_symlink_blob(self) -> tuple[Path, str]:
        blob = subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=self.repository,
            check=True,
            capture_output=True,
            input=b"first-target",
        ).stdout.decode("ascii").strip()
        self.git("update-index", "--add", "--cacheinfo", "120000", blob, "link.txt")
        self.commit("symlink")
        return self.repository / "link.txt", self.git("rev-parse", "HEAD")

    def git(self, *arguments: str) -> str:
        result = subprocess.run(
            ["git", *arguments],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def update(
        self,
        *,
        local_ref: str = "HEAD",
        remote_ref: str = "refs/heads/topic",
        local_sha: str | None = None,
    ) -> str:
        return f"{local_ref} {local_sha or self.head} {remote_ref} {'0' * 40}\n"

    def assert_binary_crlf_checkout_is_rejected(self, content: bytes, current_head: str) -> None:
        eol = self.git("ls-files", "--eol", "-z")
        self.assertIn("i/-text", eol)
        (self.repository / "tracked.txt").write_bytes(content.replace(b"\n", b"\r\n"))

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )
