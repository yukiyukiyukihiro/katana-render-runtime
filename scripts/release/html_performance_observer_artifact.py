"""Create an exclusive archive of a GN runtime_deps set and its license."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys
import tarfile
from observer_archive_files import (
    ArtifactSummary as ArtifactSummary, DigestingReader as DigestingReader,
    FileRecord as FileRecord, StableInput as StableInput, VerifiedOutput as VerifiedOutput,
    _BUFFER_SIZE as _BUFFER_SIZE, _LICENSE_NAME as _LICENSE_NAME,
    _MANIFEST_NAME as _MANIFEST_NAME, _NOFOLLOW as _NOFOLLOW, _SCHEMA as _SCHEMA,
    _canonical_file as _canonical_file, _open_relative as _open_relative,
    _relative_state as _relative_state, _state as _state,
)
from observer_archive_output import _add_file as _add_file, _verify_output as _verify_output
from observer_input_records import _hash_descriptor as _hash_descriptor, _runtime_paths as _runtime_paths
from observer_archive_files import _canonical_directory, _read_stable
from observer_archive_output import _write_outputs
from observer_input_records import _collect_file, _manifest_bytes


def _output_path(path: Path) -> Path:
    if (
        not path.is_absolute()
        or path.parent.resolve(strict=True) != path.parent
        or path.resolve(strict=False) != path
        or not path.parent.is_dir()
    ):
        raise ValueError("output path is not canonical")
    return path


def create_artifact(
    runtime_deps: Path,
    gn_out: Path,
    license_file: Path,
    archive_path: Path,
    manifest_path: Path,
) -> ArtifactSummary:
    runtime_deps = _canonical_file(runtime_deps)
    gn_out = _canonical_directory(gn_out)
    license_file = _canonical_file(license_file)
    if license_file.name != _LICENSE_NAME:
        raise ValueError("license input has an unexpected name")
    archive_path = _output_path(archive_path)
    manifest_path = _output_path(manifest_path)
    if archive_path == manifest_path:
        raise ValueError("archive and manifest outputs must differ")

    runtime_data, runtime_snapshot = _read_stable(runtime_deps)
    paths = _runtime_paths(runtime_data)
    if _LICENSE_NAME in paths or _MANIFEST_NAME in paths:
        raise ValueError("runtime dependency collides with a fixed archive member")
    records = [_collect_file(gn_out, value, value) for value in paths]
    license_root = _canonical_directory(license_file.parent)
    records.append(_collect_file(license_root, license_file.name, _LICENSE_NAME))
    records.sort(key=lambda record: record.archive_path)
    manifest = _manifest_bytes(records)
    archive_sha256, manifest_sha256 = _write_outputs(
        archive_path,
        manifest_path,
        runtime_snapshot,
        records,
        manifest,
    )
    return ArtifactSummary(
        archive_sha256=archive_sha256,
        manifest_sha256=manifest_sha256,
        file_count=len(records),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-deps", type=Path, required=True)
    parser.add_argument("--gn-out", type=Path, required=True)
    parser.add_argument("--license-file", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(arguments)
    try:
        result = create_artifact(
            args.runtime_deps,
            args.gn_out,
            args.license_file,
            args.archive,
            args.manifest,
        )
    except (OSError, ValueError, RuntimeError, tarfile.TarError) as error:
        reason = (
            error.strerror or "filesystem operation failed"
            if isinstance(error, OSError)
            else str(error)
        )
        print(
            f"observer artifact creation failed: {type(error).__name__}: {reason}",
            file=sys.stderr,
        )
        return 1
    print(
        json.dumps(
            {
                "archiveSha256": result.archive_sha256,
                "manifestSha256": result.manifest_sha256,
                "fileCount": result.file_count,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
