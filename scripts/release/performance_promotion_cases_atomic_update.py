from __future__ import annotations
import contextlib
import io
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import html_performance_promotion as promotion
import html_performance_python_identity as python_identity
import run_html_performance as runner
import verify_html_performance_evidence as gate
import performance_promotion_cases_promotion_atomicity_fixture


class AtomicUpdateCases(performance_promotion_cases_promotion_atomicity_fixture.PromotionAtomicityFixture):
    def test_atomic_update_preserves_history_on_conflict_and_releases_lock(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history.json"
            history.write_bytes(b"changed")
            with patch.object(gate, "git", return_value="head\n"):
                with self.assertRaisesRegex(ValueError, "changed"):
                    promotion._atomic_history_update(root, history, b"original", b"new", "head")
            self.assertEqual(history.read_bytes(), b"changed")
            self.assertFalse(history.with_name("history.json.promotion.lock").exists())

    def test_atomic_update_rejects_concurrent_owner_and_preserves_original(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history.json"
            history.write_bytes(b"original")
            lock = history.with_name("history.json.promotion.lock")
            lock.write_bytes(b"other owner")
            with self.assertRaises(FileExistsError):
                promotion._atomic_history_update(root, history, b"original", b"new", "head")
            self.assertEqual(history.read_bytes(), b"original")
            self.assertEqual(lock.read_bytes(), b"other owner")

    def test_atomic_update_replaces_complete_bytes_and_keeps_mode(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / "history.json"
            history.write_bytes(b"original")
            history.chmod(0o640)
            with patch.object(gate, "git", return_value="head\n"):
                promotion._atomic_history_update(root, history, b"original", b"new", "head")
            self.assertEqual(history.read_bytes(), b"new")
            self.assertEqual(history.stat().st_mode & 0o777, 0o640)
            self.assertFalse(history.with_name("history.json.promotion.lock").exists())

    def test_record_rejects_unaccepted_html(self) -> None:
        bundle = gate.Bundle.__new__(gate.Bundle)
        bundle.manifest = {"head": "a" * 40}
        result: gate.JsonObject = {"head": "a" * 40, "htmlStage90": {"acceptance": False}}
        with self.assertRaisesRegex(ValueError, "HTML acceptance"):
            promotion._record(bundle, result, {}, "run", "a" * 64, "b" * 64, "c" * 64,
                              "2026-01-01T00:00:00Z")

    def test_history_schema_rejects_malformed_input(self) -> None:
        with self.assertRaises(subprocess.CalledProcessError):
            promotion._schema_validate(runner.ROOT, b'{"schema":"invalid"}')

    def test_direct_call_without_prepared_environment_is_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "bootstrap root"):
                promotion.promote(root, root, root / "proof", "run")

    def test_scientific_runtime_identity_must_match_bootstrap(self) -> None:
        root = runner.ROOT
        with (patch.object(runner, "_require_private_venv_path"),
              patch.object(runner, "_verify_prepared_python"),
              patch.object(runner, "_venv_python", return_value=Path(sys.executable)),
              patch.object(runner, "VENV", Path(sys.prefix)),
              patch.object(runner, "_file_sha256", return_value="uv-hash"),
              patch.object(python_identity, "installed_identity", return_value="different"),
              patch.dict(os.environ, {runner.UV_PATH_ENV: "/fixture/uv", runner.UV_ENV: "uv-hash",
                                      runner.IDENTITY_ENV: "expected"})):
            with self.assertRaisesRegex(ValueError, "scientific runtime"):
                promotion._runtime_identity(root)

    def test_cli_does_not_echo_untrusted_arguments(self) -> None:
        stream = io.StringIO()
        with (patch.object(sys, "argv", ["promotion", "--unexpected", "private-value"]),
              contextlib.redirect_stderr(stream)):
            self.assertEqual(promotion.main(), 1)
        self.assertNotIn("private-value", stream.getvalue())
