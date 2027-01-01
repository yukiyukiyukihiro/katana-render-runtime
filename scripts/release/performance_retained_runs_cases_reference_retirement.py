from __future__ import annotations
import producer_build_locks
import producer_flow
import json
import os
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import html_performance_retained_runs as retention
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
import performance_retained_runs_cases_retained_runs_fixture


class ReferenceRetirementCases(performance_retained_runs_cases_retained_runs_fixture.RetainedRunsFixture):
    def test_reference_retirement_resumes_only_after_selection_changes(self) -> None:
        old = self.root / "tmp/quality/owner/previous/measurement/bundle"
        old_payload = old / "payload/0/stdout.raw"
        old_payload.parent.mkdir(parents=True)
        old_payload.write_bytes(b"old")
        old_manifest = old / "bundle.json"
        old_manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1",
            "attempts": [{}] * 84,
            "files": [{"relativePath": "payload/0/stdout.raw", "originalPath": str(old_payload),
                       "sha256": gate.sha256(old_payload)}],
        }))
        old_sha = gate.sha256(old_manifest)
        self.mark(old_sha)
        new = self.root / "tmp/replacement/bundle.json"
        new.parent.mkdir()
        new.write_text(json.dumps({"schema": "krr-html-performance-release-bundle-v1",
                                   "attempts": [{}] * 84, "files": []}))
        new_sha = gate.sha256(new)
        retention.stage_reference_change(self.root, new, new_sha)
        retention.reconcile_reference(self.root)
        self.assertEqual(gate.sha256(old_manifest), old_sha)
        self.assertEqual(old_payload.read_bytes(), b"old")

        retention.stage_reference_change(self.root, new, new_sha)
        self.mark(new_sha)
        missing = new.rename(new.with_suffix(".saved"))
        with self.assertRaisesRegex(ValueError, "replacement reference is missing"):
            retention.reconcile_reference(self.root)
        self.assertEqual(gate.sha256(old_manifest), old_sha)
        missing.rename(new)
        with retention.managed_output(self.root):
            self.assertFalse(old.exists())
        self.assertEqual(retention.reconcile_reference(self.root), new_sha)
        self.assertEqual(gate.sha256(new), new_sha)

    def test_incomplete_previous_run_is_swept_without_touching_foreign_directory(self) -> None:
        self.namespace.mkdir(parents=True)
        stale = self.namespace / ("run-" + "0" * 32)
        foreign = self.namespace / "outside"
        stale.mkdir()
        foreign.mkdir()
        with retention.managed_output(self.root) as candidate:
            self.assertFalse(stale.exists())
            self.seal(candidate, "candidate")
        self.assertEqual(set(self.namespace.iterdir()), {foreign, candidate.parent})

    def test_registers_only_the_marked_baseline_and_copies_its_payload(self) -> None:
        bundle = self.root / "imported"
        bundle.mkdir()
        (bundle / "sample").write_bytes(b"measurement")
        manifest = bundle / "bundle.json"
        manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1",
            "files": [{"originalPath": "/old-machine/sample", "relativePath": "sample",
                       "sha256": gate.sha256(bundle / "sample")}],
        }))
        with self.assertRaisesRegex(ValueError, "not marked"):
            with retention.managed_output(self.root, baseline=bundle):
                self.fail("an unmarked reference was registered")
        self.mark(gate.sha256(manifest))
        with retention.managed_output(self.root, baseline=bundle) as candidate:
            self.seal(candidate, "candidate")
        (bundle / "sample").unlink()
        retained = set(self.namespace.iterdir()) - {candidate.parent}
        self.assertEqual(len(retained), 1)
        baseline = next(iter(retained)) / "measurement/bundle"
        self.assertEqual((baseline / "sample").read_bytes(), b"measurement")

    def test_default_cli_retains_locally_and_preserves_ci_artifact_path(self) -> None:
        argv = ["produce", "--repo", str(self.root), "--catalog-plan", str(self.root / "catalog")]
        with (patch.object(sys, "argv", argv),
              patch.object(producer_build_locks, "candidate_build_locks", return_value=nullcontext()),
              patch.object(producer_flow, "produce") as produce):
            with patch.dict(os.environ, {}, clear=True):
                producer.main()
                self.assertTrue(produce.call_args.args[1].is_relative_to(self.namespace))
                self.assertEqual(list(self.namespace.iterdir()), [])
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=True):
                producer.main()
                self.assertEqual(produce.call_args.args[1], Path("tmp/html-performance-producer").resolve())
