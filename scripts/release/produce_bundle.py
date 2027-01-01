from __future__ import annotations
import producer_files

import verify_html_performance_evidence as gate
import html_performance_transport_scratch as transport_scratch

from performance_production import PerformanceRun
from producer_batch import _catalog_ordered_attempts, _row_condition_id
from producer_blobs import _program_transport_sources
from producer_input_types import FilePin
from producer_transport import write_transport_bundle


def _bundle(job: PerformanceRun) -> None:
    for folder, expected, result, manifest_pin in job.expected_all:
        if job.fixed_epoch is None:
            expected["sourcePair"] = {"before": job.build_inputs.source_before, "end": job.source_end,
                "approvedSourceRef": job.approved, "inputPins": [job.approved, job.build_inputs.capacity_input],
                "approvedInventoryDigest": job.inventory_digest, "snapshot": job.build_inputs.snapshot}
        else:
            if job.fixed_pair is None or job.fixed_context_pin is None:
                raise ValueError("fixed epoch source contract is missing")
            expected["sourcePair"] = {"schema": "krr-html-performance-source-epoch-v3",
                "epochSourcePair": job.fixed_pair, "epochContextRef": job.fixed_context_pin,
                "beforeContextRef": job.before_pin, "endContextRef": job.end_pin}
        expected["endpointRefs"] = {"before": job.before_pin, "end": job.end_pin}
        result.update(job.flags)
        expected_pin = producer_files.write(folder / "expected-enriched.json", expected)
        result_pin = producer_files.write(folder / "result.json", result)
        job.transport_attempts.append({"expected": expected_pin, "result": result_pin, "pairManifest": manifest_pin})
        job.refs.extend([expected_pin, result_pin, manifest_pin, *expected["reportPins"]])
    if job.catalog_conditions is not None:
        # 個別実行の順序と目録順は異なるため、証跡の目録だけを正規順へ戻す。
        job.transport_attempts = _catalog_ordered_attempts(
            job.all_condition_ids, [*job.resumed_ids, *map(_row_condition_id, job.completed_rows)], job.transport_attempts,
        )
    # 終了後に確定したrawとclosure記録も同じ輸送SHAへ束縛する。
    for log_directory in [job.lifecycle, *(job.output / "builds").glob("*.lifecycle")]:
        for path in sorted(log_directory.rglob("*")):
            if path.is_file():
                job.refs.append(FilePin(path=str(path), sha256=gate.sha256(path)))
    # 生成物だけを輸送し、巨大なCargo targetは公開artifactへ混入させない。
    job.bundle = job.output / "bundle"
    with (transport_scratch.transport_workspace(job.root / "tmp") as staging,
          _program_transport_sources(staging, job.root, job.checkout_sources, job.program_records, job.refs,
                                     git_query=job.git_query) as program_sources):
        transport_sources = dict(job.reference_proof.transport_sources) if job.reference_proof else {}
        for program_logical, physical in program_sources.items():
            program_prior = transport_sources.setdefault(program_logical, physical)
            gate.require(gate.sha256(program_prior) == gate.sha256(physical), "program transport source collision differs")
        for prior_bundle in (job.resumed_bundle, job.origin_bundle):
            if prior_bundle is not None:
                for item in gate._objects(prior_bundle.manifest.get("files"), "previous transport files"):
                    logical_path = gate._text(item.get("originalPath"), "previous transport path")
                    pin = {"path": logical_path, "sha256": gate._text(item.get("sha256"), "previous transport SHA")}
                    physical = prior_bundle.file(pin)
                    if logical_path in transport_sources:
                        gate.require(gate.sha256(transport_sources[logical_path]) == pin["sha256"],
                                     "transport source collision differs")
                    else:
                        transport_sources[logical_path] = physical
        ref_hashes: dict[str, str] = {}
        for ref in job.refs:
            previous_sha = ref_hashes.setdefault(ref["path"], ref["sha256"])
            gate.require(previous_sha == ref["sha256"], "transport references conflict")
        write_transport_bundle(job.bundle, job.head, job.refs, job.transport_attempts, source_paths=transport_sources,
                               staging=staging)
