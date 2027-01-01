from __future__ import annotations
import producer_files
import producer_pins

import os
import platform
import shutil
import stat
from contextlib import contextmanager
from pathlib import Path
from collections.abc import Iterator, Mapping, Sequence
import verify_html_performance_evidence as gate

from producer_blobs import _clone_transport_file
from producer_input_types import FilePin


@contextmanager
def _transport_output_directory(bundle: Path) -> Iterator[None]:
    bundle.mkdir()
    owner = bundle.lstat()
    try:
        yield
    except BaseException as error:
        try:
            current = bundle.lstat()
            gate.require(stat.S_ISDIR(current.st_mode) and (current.st_dev, current.st_ino)
                         == (owner.st_dev, owner.st_ino), "incomplete transport directory ownership changed")
            shutil.rmtree(bundle)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as cleanup_error:
            error.add_note(f"Incomplete transport cleanup failed: {cleanup_error}")
        raise


def write_transport_bundle(bundle: Path, head: str, refs: Sequence[FilePin],
                           attempts: list[dict[str, FilePin]], *,
                           source_paths: Mapping[str, Path] | None = None,
                           staging: Path | None = None) -> dict[str, str]:
    transport_files: list[gate.JsonObject] = []
    relative_paths: dict[str, str] = {}
    transport: gate.JsonObject = {"schema": "krr-html-performance-release-bundle-v1", "head": head,
                                  "files": transport_files, "attempts": attempts}
    unique = {ref["path"]: ref for ref in refs}
    destination_root = bundle if staging is None else staging / "bundle"
    if staging is not None and (bundle.exists() or bundle.is_symlink()):
        raise FileExistsError(bundle)
    with _transport_output_directory(destination_root):
        for index, ref in enumerate(unique.values()):
            original = (source_paths or {}).get(ref["path"], Path(ref["path"]))
            if source_paths is not None and ref["path"] in source_paths:
                producer_pins._pinned_file(original, ref["sha256"])
            relative = f"payload/{index}/{original.name}"
            destination = destination_root / relative
            destination.parent.mkdir(parents=True)
            if platform.system() == "Darwin":
                _clone_transport_file(original, destination, ref["sha256"])
            else:
                shutil.copyfile(original, destination)
            os.chmod(destination, stat.S_IMODE(original.stat().st_mode))
            transport_files.append({"originalPath": ref["path"], "relativePath": relative,
                                    "sha256": ref["sha256"]})
            relative_paths[ref["path"]] = relative
        producer_files.write(destination_root / "bundle.json", transport)
        if staging is not None:
            if bundle.exists() or bundle.is_symlink():
                raise FileExistsError(bundle)
            destination_root.rename(bundle)
    return relative_paths
