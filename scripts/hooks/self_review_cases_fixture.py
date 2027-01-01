from __future__ import annotations
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
from release_self_review_gate import verify_release_review
from self_review_cases_support import HEAD, THREAD


class SelfReviewFixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name).resolve()
        self.root = self.home / "repository"
        self.root.mkdir()
        self.ledger = self.home / ".codex" / "hooks" / "task-state" / f"{THREAD}.json"
        self.ledger.parent.mkdir(parents=True)
        self.review: dict[str, object] = {
            "id": "pre-pr-self-review",
            "state": "done",
            "reviewed_head": HEAD,
            "pending_fixes": [],
        }
        self.document: dict[str, object] = {
            "session_id": THREAD,
            "cwd": str(self.root),
            "mode": "work",
            "tasks": [
                self.review,
                {"id": "release-ci", "state": "pending"},
                {"id": "full-quality-gate", "state": "pending"},
            ],
        }
        self.write_ledger()
        git = mock.patch("release_self_review_gate.command")
        self.git = git.start()
        self.addCleanup(git.stop)
        self.git.side_effect = ["release/v0.4.24\n", HEAD + "\n", ""]

    def write_ledger(self) -> None:
        self.ledger.write_text(json.dumps(self.document), encoding="utf-8")

    def verify(self, thread: str = THREAD) -> None:
        verify_release_review(self.root, self.home, thread)

    def add_minimum_reproduction(self, *, input_digest: str = "b" * 64,
                                 record_update: dict[str, object] | None = None,
                                 log: bytes = b"minimum reproduction\n") -> None:
        evidence = self.root / "tmp" / "minimum-reproduction"
        evidence.mkdir(parents=True, exist_ok=True)
        log_path = evidence / "stdout.log"
        log_path.write_bytes(log)
        record = {
            "exit_code": 0,
            "command": ["just", "automation-validation-timing-test"],
            "cwd": str(self.root),
            "input_digest": input_digest,
            "head_at_start": HEAD,
            "head_at_end": HEAD,
            "dirty_at_start": False,
        }
        if record_update:
            record.update(record_update)
        record_path = evidence / "exit.json"
        record_path.write_text(json.dumps(record), encoding="utf-8")
        self.review["heavy_failure"] = {
            "input_digest": input_digest,
            "minimum_reproduction": {
                "record": str(record_path.relative_to(self.root)),
                "log": str(log_path.relative_to(self.root)),
                "log_sha256": hashlib.sha256(log).hexdigest(),
            },
        }
        self.write_ledger()
