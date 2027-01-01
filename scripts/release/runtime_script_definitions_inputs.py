"""Reviewed physical inputs of the runtime bundle definitions test."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

import runtime_script_fingerprint_files as common

PROFILE = "runtime-unused-bundle-definitions"
SEMANTIC_SCOPE = "krr-runtime-definitions-profile-inputs-v1"
PROBE = "scripts/runtime-bundles/runtime-definitions-input-probe.ts"
REVIEWED = {
    "scripts/runtime-bundles/runtime-bundle-definitions_test.ts": "fa4c7d9bfb4985ae06bbc5460c38242a985b5fc3e5daadb08f7c1ee0d598f304",
    "scripts/runtime-bundles/runtime-bundle-definitions.ts": "f6fb89d05da838b8344e819d4a2b3e1516d52f4f9770e5325c59c0cdbcc2973e",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/mathjax/runtime_definition.ts": "cf14afd754ec08c404949f0198e5cb2ab9a53a1ad9b760af9f2326b351bcad73",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/zenuml/runtime_definition.ts": "b401e9feb6bf87d2201fcfea980cec882149a7f973146f6e627521301bbead77",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/mermaid/runtime_definition.ts": "be783859f24a925b49fd2f3e37a1f8ed55a535458346a40d2d0535b18df83f83",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/drawio/runtime_definition.ts": "5299bfb94684f44eb617e24a2fe87a8c2172963a020960f95890abbef8c7b171",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/mermaid/runtime_entrypoint.ts": "8456e1d975a1c3eef4dd3ab542e1c2802b289f3d87b20715ee7d3cc9a4d97296",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/shared/runtime_bundle.ts": "300f0dea363397cb845b45666570e6431237b4a12c41627e6ca0a84d0303daa1",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/shared/dom_fragments.ts": "49f44c0edde376b9c8ccebfcc119372dfb7237951132ec70a5caee7b812d40e6",
}
COLLECTOR = {
    "scripts/runtime-bundles/runtime-unused-import-scan.ts": "c63b737b53103dddf77fa404da6db711573f26e380677d6e18bb7fc4a3b53a61",
    PROBE: "a6501a251f877d0bcd378bcf9ea8f9da3aaf7cb284a8fd36dfc0d950b49f80dd",
}


def _records(repo: Path) -> list[dict[str, object]]:
    expected = {**REVIEWED, **COLLECTOR}
    rows = [common._regular_record(repo, name) for name in sorted(expected)]
    if any(row.get("sha256") != expected[name] for name, row in zip(sorted(expected), rows, strict=True)):
        raise ValueError("definitions_reviewed_source_changed")
    return rows


def collect(repo: Path) -> str:
    """Refuse new imports, dynamic behavior, or modified reviewed inputs."""
    before = _records(repo)
    argv = ["bun", PROBE]
    expected_sources = sorted(str(repo / name) for name in REVIEWED)
    expected = {"sources": expected_sources, "tools": [], "dedicatedTools": []}
    for _ in range(2):
        run = subprocess.run(argv, cwd=repo, env=dict(os.environ), capture_output=True, check=False)
        if run.returncode != 0 or json.loads(run.stdout) != expected or _records(repo) != before:
            raise ValueError("definitions_import_inventory_changed")
    return common._digest({"scope": SEMANTIC_SCOPE, "records": before, "imports": expected})
