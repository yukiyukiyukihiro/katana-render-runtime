from __future__ import annotations
import push_contract_types
import push_github
import base64
import hashlib
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueMergePathsTest(PushIssueIssueFixtureBase):
    def test_merge_new_addition_without_other_parent_origin_stays_ambiguous(self) -> None:
        source_entry = ("blob", "100644", "a" * 40)
        new_entry = ("blob", "100644", "b" * 40)
        trees = {"parent": {"old.rs": source_entry}, "other": {}, "merge": {"new.rs": new_entry}}
        records = (("D", ("old.rs",)), ("A", ("new.rs",)))
        proven = subject._prove_path_additions(
            ["old.rs"], records, "parent", "merge", ["parent", "other"],
            {"parent": {"old.rs"}, "other": set()}, trees.__getitem__,
        )
        with self.assertRaisesRegex(subject.ContractViolation, "削除と同一edgeの追加"):
            subject._advance_path_state(["old.rs"], proven)

    def test_merge_other_parent_tracked_copy_is_not_independent_addition(self) -> None:
        source_entry = ("blob", "100644", "a" * 40)
        copied_entry = ("blob", "100644", "b" * 40)
        trees = {
            "parent": {"old.rs": source_entry},
            "other": {"copied.rs": copied_entry},
            "merge": {"copied.rs": copied_entry},
        }
        records = (("D", ("old.rs",)), ("A", ("copied.rs",)))
        proven = subject._prove_path_additions(
            ["old.rs"], records, "parent", "merge", ["parent", "other"],
            {"parent": {"old.rs"}, "other": {"copied.rs"}}, trees.__getitem__,
        )
        with self.assertRaisesRegex(subject.ContractViolation, "削除と同一edgeの追加"):
            subject._advance_path_state(["old.rs"], proven)

    def test_deleted_state_skips_large_edge_after_full_commit_dag_validation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            git = self.local_fixture_git(repository)
            source = self.prepare_local_history_repository(
                repository,
                initial_branch="main",
                baseline_files=(("old.rs", "obsolete implementation\n"),),
            )
            git("rm", "old.rs")
            git("commit", "-qm", "retire source")
            retired = git("rev-parse", "HEAD")
            for index in range(300):
                (repository / f"unrelated-{index}.txt").write_text(f"unrelated asset {index}\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "large unrelated change")
            head = git("rev-parse", "HEAD")
            calls: list[str] = []
            with patch.object(push_github, "_gh_json", side_effect=self.remote_git_history(repository, calls)):
                remote = subject._pr_surviving_paths_at_head("owner/repo", source, head, ["old.rs"], {})
            self.assertEqual(remote, [])
            self.assertEqual(subject._local_surviving_paths_at_head(repository, source, head, ["old.rs"], {}), remote)
            self.assertIn(f"repos/owner/repo/git/commits/{head}", calls)
            self.assertNotIn(f"repos/owner/repo/compare/{retired}...{head}", calls)

    def test_tree_proof_rejects_wrong_identity_and_malformed_entries(self) -> None:
        commit_sha, tree_sha, blob_sha = (character * 40 for character in "abc")
        entry = {"path": "source.rs", "type": "blob", "mode": "100644", "sha": blob_sha}
        valid = {"sha": tree_sha, "truncated": False, "tree": [entry]}
        invalid = [
            {**valid, "sha": "d" * 40},
            {**valid, "truncated": True},
            {**valid, "tree": [entry, entry]},
            {**valid, "tree": [{**entry, "mode": "040000"}]},
            {**valid, "tree": [{**entry, "type": "unknown"}]},
            {**valid, "tree": [{**entry, "path": "../source.rs"}]},
            {**valid, "tree": [{**entry, "sha": "invalid"}]},
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                with patch.object(push_github, "_gh_json", return_value=payload):
                    with self.assertRaises(subject.ContractViolation):
                        subject._git_tree_entries(
                            repository="owner/repo", commit_sha=commit_sha,
                            label="closed Issue provenance",
                            commit_payload={"sha": commit_sha, "tree": {"sha": tree_sha}},
                        )

    def test_blob_proof_validates_identity_encoding_content_and_reuses_cache(self) -> None:
        data = b"immutable source\n"
        sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        valid = {"sha": sha, "size": len(data), "encoding": "base64", "content": base64.b64encode(data).decode()}
        cache: dict[str, bytes] = {}
        with patch.object(push_github, "_gh_json", return_value=valid) as loader:
            self.assertEqual(subject._pr_blob_bytes("owner/repo", sha, cache), data)
            self.assertEqual(subject._pr_blob_bytes("owner/repo", sha, cache), data)
        self.assertEqual(loader.call_count, 1)
        invalid = [
            {**valid, "sha": "d" * 40}, {**valid, "encoding": "hex"},
            {**valid, "size": len(data) + 1}, {**valid, "size": subject._MAX_PROVENANCE_BLOB_BYTES + 1},
            {**valid, "content": "invalid base64!"},
            {**valid, "content": base64.b64encode(b"different source\n").decode()},
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                with patch.object(push_github, "_gh_json", return_value=payload):
                    with self.assertRaises(subject.ContractViolation):
                        subject._pr_blob_bytes("owner/repo", sha, {})
        with patch.object(push_github, "_gh_json", return_value=valid):
            with patch.object(push_contract_types, "_MAX_PROVENANCE_BLOB_BYTES", len(data)):
                with self.assertRaisesRegex(subject.ContractViolation, "cacheが上限超過"):
                    subject._pr_blob_bytes("owner/repo", sha, {"e" * 40: b"existing"})

    def test_native_copy_detector_isolates_inherited_git_environment_and_global_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subject._run_git(repository, "init", "-q", "--initial-branch=main")
            subject._run_git(repository, "config", "user.email", "test@example.com")
            subject._run_git(repository, "config", "user.name", "Hook test")
            (repository / "README.md").write_text("real repository\n", encoding="utf-8")
            subject._run_git(repository, "add", ".")
            subject._run_git(repository, "commit", "-qm", "baseline")
            git_directory = repository / ".git"
            head = subject._run_git(repository, "rev-parse", "HEAD")
            objects_before = {path.relative_to(git_directory / "objects") for path in (git_directory / "objects").rglob("*") if path.is_file()}
            sentinel = repository / "external-diff-ran"
            external = repository / "external.sh"
            external.write_text(f"#!/bin/sh\ntouch '{sentinel}'\n", encoding="utf-8")
            external.chmod(0o755)
            global_config = repository / "global-config"
            global_config.write_text(f"[diff]\n external = {external}\n", encoding="utf-8")
            data = "".join(f"source implementation line {index}\n" for index in range(100)).encode()
            edited = data.replace(b"line 99\n", b"changed final line\n")
            blobs = {hashlib.sha1(f"blob {len(blob)}\0".encode() + blob).hexdigest(): blob for blob in (data, edited)}
            original_sha, copied_sha = blobs
            inherited = {
                "GIT_DIR": str(git_directory), "GIT_COMMON_DIR": str(git_directory),
                "GIT_WORK_TREE": str(repository), "GIT_INDEX_FILE": str(git_directory / "index"),
                "GIT_OBJECT_DIRECTORY": str(git_directory / "objects"),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(git_directory / "objects"),
                "GIT_CONFIG_GLOBAL": str(global_config), "GIT_EXTERNAL_DIFF": str(external),
            }
            with patch.dict(os.environ, inherited):
                copies = subject._native_copy_sources(
                    {"old.rs": ("blob", "100644", original_sha)},
                    {"copied.rs": ("blob", "100755", copied_sha)}, blobs.__getitem__,
                )
            self.assertEqual(copies, {"copied.rs": "old.rs"})
            self.assertFalse(sentinel.exists())
            self.assertEqual(subject._run_git(repository, "rev-parse", "HEAD"), head)
            objects_after = {path.relative_to(git_directory / "objects") for path in (git_directory / "objects").rglob("*") if path.is_file()}
            self.assertEqual(objects_after, objects_before)
