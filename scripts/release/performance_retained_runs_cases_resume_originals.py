from __future__ import annotations
import json
from pathlib import Path
import html_performance_retained_runs as retention
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
import performance_retained_runs_cases_retained_runs_fixture


class ResumeOriginalsCases(performance_retained_runs_cases_retained_runs_fixture.RetainedRunsFixture):
    def test_resume_keeps_originals_until_formally_complete(self) -> None:
        with retention.managed_output(self.root) as baseline:
            self.mark(self.seal(baseline, "baseline"))

        def seal_with_originals(output: Path, originals: list[Path], *, final: bool = False) -> Path:
            payload = output / "original"
            payload.parent.mkdir(parents=True, exist_ok=True)
            payload.write_bytes(str(output).encode())
            originals = [*originals, payload]
            bundle = output / "bundle"
            bundle.mkdir()
            rows = []
            for index, original in enumerate(originals):
                copy = bundle / str(index)
                copy.write_bytes(original.read_bytes())
                rows.append({"originalPath": str(original), "relativePath": str(index),
                             "sha256": gate.sha256(original)})
            manifest = bundle / "bundle.json"
            manifest.write_text(json.dumps({"schema": "krr-html-performance-release-bundle-v1",
                                            "head": "head", "attempts": [{}] * (84 if final else 1),
                                            "files": rows}))
            ids = [str(index) for index in range(84 if final else len(originals))]
            (output / "batch-receipt.json").write_text(json.dumps({
                "schema": "krr-html-performance-batch-receipt-v2", "status": "closed",
                "head": "head",
                "conditionIds": ids, "completeConditionIds": ids, "formalAccepted": final,
                "bundle": {"path": str(manifest), "sha256": gate.sha256(manifest)},
            }))
            return payload

        originals: list[Path] = []
        identities: list[int] = []
        runs: list[Path] = []
        for _ in range(3):
            with retention.managed_output(self.root) as output:
                original = seal_with_originals(output, originals)
            originals.append(original)
            identities.append(original.stat().st_ino)
            runs.append(output.parent)
            self.assertEqual([path.stat().st_ino for path in originals], identities)
            self.assertEqual(set(self.namespace.iterdir()), {baseline.parent, *runs})
        displaced = self.root / "displaced"
        runs[0].rename(displaced)
        retention.reconcile_reference(self.root)
        self.assertTrue(all(run.is_dir() for run in runs[1:]))
        displaced.rename(runs[0])
        with retention.managed_output(self.root) as final:
            seal_with_originals(final, originals, final=True)
        self.assertEqual(set(self.namespace.iterdir()), {baseline.parent, *runs, final.parent})
        producer.write_formal_verification_receipt(final / "bundle", "head", {
            "head": "head", "conditions": 84, "candidateConditions": 84, "checks": 1680,
            "htmlStage90": {"acceptance": True, "fontIdentityEquivalence": "established"},
            "performanceNonregression": True,
        })
        retention.reconcile_reference(self.root)
        self.assertEqual(set(self.namespace.iterdir()), {baseline.parent, final.parent})

    def test_missing_or_changed_original_refuses_pruning(self) -> None:
        with retention.managed_output(self.root) as first:
            self.seal(first, "first")
            original = first / "original"
            original.write_bytes(b"original")
        with retention.managed_output(self.root) as second:
            self.seal(second, "second")
            bundle = second / "bundle"
            copy = bundle / "copy"
            copy.write_bytes(original.read_bytes())
            manifest = bundle / "bundle.json"
            manifest.write_text(json.dumps({"schema": "krr-html-performance-release-bundle-v1",
                "files": [{"originalPath": str(original), "relativePath": "copy",
                           "sha256": gate.sha256(copy)}]}))
            receipt = gate.read_json(second / "batch-receipt.json")
            receipt["bundle"] = {"path": str(manifest), "sha256": gate.sha256(manifest)}
            (second / "batch-receipt.json").write_text(json.dumps(receipt))
            original.write_bytes(b"changed")
        self.assertTrue(first.is_dir())
        self.assertTrue(second.is_dir())
        with retention.managed_output(self.root) as fresh:
            self.seal(fresh, "fresh")
        self.assertEqual(set(self.namespace.iterdir()), {fresh.parent})

    def test_successive_managed_runs_prune_only_superseded_legacy_stdout(self) -> None:
        legacy = self.root / "tmp/quality/owner"

        def old_bundle(name: str, *, measurement: bool = True) -> tuple[Path, Path, Path]:
            directory = legacy / name / "measurement"
            payload = directory / "bundle/payload/0/stdout.raw"
            payload.parent.mkdir(parents=True)
            payload.write_bytes(b"raw")
            original = directory.with_name("measurement.lifecycle") / "tool-query-1/stdout.raw"
            original.parent.mkdir(parents=True)
            original.write_bytes(b"raw")
            manifest = directory / "bundle/bundle.json"
            manifest.write_text(json.dumps({
                "schema": "krr-html-performance-release-bundle-v1",
                "attempts": [{}] if measurement else [],
                "files": [{"relativePath": "payload/0/stdout.raw", "originalPath": str(original)}],
            }))
            return manifest, payload, original

        active, baseline_copy, baseline_original = old_bundle("active")
        self.mark(gate.sha256(active))
        _, unrelated_copy, unrelated_original = old_bundle("build-only", measurement=False)
        for index in range(3):
            manifest, payload, original = old_bundle(f"superseded-{index}")
            unbundled = original.parent.parent / "unbundled/stdout.raw"
            unbundled.parent.mkdir()
            unbundled.write_bytes(b"raw")
            with retention.managed_output(self.root) as candidate:
                self.seal(candidate, str(index))
            self.assertTrue(manifest.is_file())
            self.assertFalse(any(path.exists() for path in (payload, original, unbundled)))
            self.assertTrue(all(p.is_file() for p in (
                baseline_copy, baseline_original, unrelated_copy, unrelated_original,
            )))
            self.assertEqual(list(self.namespace.iterdir()), [candidate.parent])
