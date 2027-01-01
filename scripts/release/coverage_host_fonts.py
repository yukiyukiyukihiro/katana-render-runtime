from __future__ import annotations
import coverage_host_files

import json
from pathlib import Path
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
)
from coverage_host_files import _canonical, _path_id, _record_file, _sha256


def _record_fonts(records: dict[str, dict[str, object]]) -> int:
    output = coverage_host_files._run(["/usr/sbin/system_profiler", "SPFontsDataType", "-json"], timeout=60)
    try:
        payload = json.loads(output)
    except json.JSONDecodeError as error:
        raise LocalCoverageContextError("font_inventory_invalid") from error
    rows = payload.get("SPFontsDataType") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows:
        raise LocalCoverageContextError("font_inventory_empty")
    return _record_font_rows(rows, records)


def _record_font_rows(rows: list[object], records: dict[str, dict[str, object]]) -> int:
    seen: dict[str, str] = {}
    count = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.get("enabled") != "yes" or row.get("valid") != "yes":
            raise LocalCoverageContextError("font_inventory_incomplete")
        raw_path = row.get("path")
        faces = row.get("typefaces")
        if not isinstance(raw_path, str) or not raw_path or not isinstance(faces, list) or not faces:
            raise LocalCoverageContextError("font_inventory_incomplete")
        try:
            path = Path(raw_path).resolve(strict=True)
        except OSError as error:
            raise LocalCoverageContextError("font_file_unavailable") from error
        path_id = _path_id(path)
        if path_id not in seen:
            data = _record_file(path, records, f"font-file:{path_id}")
            seen[path_id] = _sha256(data)
        if any(not isinstance(face, dict) or face.get("valid") != "yes" for face in faces):
            raise LocalCoverageContextError("font_face_inventory_incomplete")
        row_digest = _sha256(_canonical({
            "enabled": row["enabled"], "valid": row["valid"], "type": row.get("type", ""),
            "fontSha256": seen[path_id], "faces": faces,
        }))
        records[f"font-row:{index}"] = {"sha256": row_digest, "size": len(faces)}
        count += len(faces)
    if not count:
        raise LocalCoverageContextError("font_inventory_empty")
    return count
