"""公開版 Draw.io の Arista 画像に対応する Cargo の解決先を確認する。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from freshness_metadata import _runtime_metadata, cargo_metadata
from module_svg_provenance import (
    REGISTRY, _list, _lock_entry, _object, _package, _resolved_dependency, _source_history,
    verify_registry_requirement,
)

NAME = "katana-render-drawio-assets"
# 展開済みのファイルも公開物と照合し、ローカルでの書き換えを検出する。
FILES = {
    "assets/drawio-arista-resources.bin.br": "4ba896cc41760f62c595338354d7fc7ad6540d89e288f1678d4ca98f761289e5",
    "src/drawio_arista_resources_index.rs": "7541596450faf69ca2d1e5e35817fbeef34f3ec149e10aa1e0bd7638b1dd65bf",
}


def arista_directory(root: Path, metadata: dict[str, object]) -> Path:
    runtime, node = _runtime_metadata(metadata)
    proof = _object(json.loads((root / "docs/release/module-proofs.json").read_bytes()), "proofs")
    row = _object(_object(proof.get("crates"), "crates").get(NAME), NAME)
    version = row.get("version")
    if not isinstance(version, str):
        raise ValueError("missing Draw.io asset version")
    dependencies = [d for d in _list(runtime.get("dependencies"), "dependencies") if d.get("name") == NAME]
    if len(dependencies) != 1 or dependencies[0].get("kind") != "dev" or dependencies[0].get("rename"):
        raise ValueError("expected one direct Draw.io asset dev-dependency")
    verify_registry_requirement(dependencies[0], version)
    edge = _resolved_dependency(node, NAME, version)
    owner = _package(_list(metadata.get("packages"), "packages"), NAME, version)
    if owner.get("source") != REGISTRY or owner.get("id") != edge.get("pkg"):
        raise ValueError("invalid Draw.io asset owner")
    if _lock_entry(root, NAME, version)["checksum"] != row.get("checksum") or _source_history(owner) != row.get("source_sha"):
        raise ValueError("Draw.io assets differ from the published crate")
    directory = Path(str(owner["manifest_path"])).parent.resolve(strict=True)
    verify_arista_files(directory)
    return directory


def verify_arista_files(directory: Path) -> None:
    for relative, digest in FILES.items():
        source = directory / relative
        if source.resolve() != source or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected published Draw.io asset: {relative}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    print(json.dumps(str(arista_directory(root, cargo_metadata(root)))))
