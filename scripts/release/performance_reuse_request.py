from __future__ import annotations

import os
import re
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypedDict
import verify_html_performance_evidence as gate


SCHEMA = "krr-html-performance-source-reuse-request-v1"


ELIGIBILITY_SCHEMA = "krr-html-performance-source-reuse-eligibility-v2"


ARTIFACT_REUSE_KINDS = ("test-source-artifact-equivalence-v1",
                        "program-source-artifact-equivalence-v1",
                        "binary-bound-product-source-equivalence-v1")


class ReuseRequest(TypedDict):
    schema: str
    measuredDir: str
    measuredManifestSha256: str
    currentBuildDir: str
    currentBuildManifestSha256: str
    currentBuildArtifactPath: str
    currentBuildArtifactSha256: str


def _directory(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("bundle directory must be text")
    path = Path(value)
    if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError("bundle directory must be canonical and absolute")
    return value


def _sha(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("invalid SHA256")
    return value


def _request(value: object) -> ReuseRequest:
    keys = {"schema", "measuredDir", "measuredManifestSha256", "currentBuildDir",
            "currentBuildManifestSha256", "currentBuildArtifactPath", "currentBuildArtifactSha256"}
    if not isinstance(value, dict) or set(value) != keys or value.get("schema") != SCHEMA:
        raise ValueError("invalid source reuse request schema")
    artifact = value["currentBuildArtifactPath"]
    if not isinstance(artifact, str) or not artifact or Path(artifact).is_absolute():
        raise ValueError("invalid build artifact path")
    artifact_path = Path(artifact)
    if ".." in artifact_path.parts or str(artifact_path) != artifact:
        raise ValueError("invalid build artifact path")
    return {"schema": SCHEMA, "measuredDir": _directory(value["measuredDir"]),
            "measuredManifestSha256": _sha(value["measuredManifestSha256"]),
            "currentBuildDir": _directory(value["currentBuildDir"]),
            "currentBuildManifestSha256": _sha(value["currentBuildManifestSha256"]),
            "currentBuildArtifactPath": artifact,
            "currentBuildArtifactSha256": _sha(value["currentBuildArtifactSha256"])}


@contextmanager
def _new_git_query(parent: Path) -> Iterator[gate.GitQuery]:
    from produce_html_performance_evidence import _make_git_query

    # 照会ログの物理pinはこの認証中だけ使い、結果へ持ち出さない。
    with tempfile.TemporaryDirectory(prefix="source-reuse-git-", dir=parent) as directory:
        scratch = Path(directory).resolve()
        yield _make_git_query(scratch, scratch_root=scratch)


def _validate(request: ReuseRequest, root: Path, *, git_query: gate.GitQuery,
              memory_policy_version: str | None = None) -> gate.JsonObject:
    return gate.verify_source_reuse(
        Path(request["measuredDir"]), root, request["measuredManifestSha256"],
        Path(request["currentBuildDir"]), request["currentBuildManifestSha256"],
        request["currentBuildArtifactPath"], request["currentBuildArtifactSha256"],
        git_query=git_query, **gate._memory_policy_kwargs(memory_policy_version),
    )


def _request_path(path: Path, root: Path, *, existing: bool) -> Path:
    root = root.resolve(strict=True)
    tmp = root / "tmp"
    if not path.is_absolute() or path.parent.resolve(strict=True) != path.parent:
        raise ValueError("request path must be canonical and absolute")
    if not path.is_relative_to(tmp) or path == tmp:
        raise ValueError("request must be inside repository tmp")
    if existing:
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or path.is_symlink() or path.resolve() != path:
            raise ValueError("request must be a canonical regular file")
    return path


def _stamp(metadata: os.stat_result) -> tuple[int, int, int, int, int, int]:
    return (metadata.st_dev, metadata.st_ino, metadata.st_mode, metadata.st_size,
            metadata.st_mtime_ns, metadata.st_ctime_ns)


def _eligibility_matches(stored: object, current: gate.JsonObject | None) -> bool:
    if stored == current:
        return True
    if not isinstance(stored, dict) or current is None:
        return False
    old_kind = stored.get("reuseKind")
    if (old_kind not in {"test-source-artifact-equivalence-v1",
                         "program-source-artifact-equivalence-v1"}
            or current.get("reuseKind") != "binary-bound-product-source-equivalence-v1"):
        return False
    # WHY: 再認証結果の名称だけを比較時に読み替え、過去の記録は変更しない。
    return {**stored, "reuseKind": current["reuseKind"]} == current
