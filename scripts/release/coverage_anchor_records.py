from __future__ import annotations
import coverage_anchor_paths

import json
import os
import secrets
import stat
from pathlib import Path
from typing import cast
from coverage_anchor_paths import (
    Anchor, PRODUCERS, SCHEMA, SHA256_RE, _anchor_path,
)


def _read(directory: Path, producer: str) -> Anchor | None:
    path = _anchor_path(directory, producer)
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as source:
            info = os.fstat(source.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_nlink != 1
            ):
                return None
            value = json.loads(source.read())
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict):
        return None
    state = value.get("state")
    if (
        set(value)
        != {"schema", "producer", "identitySha256", "epoch", "state", "receiptSha256"}
        or value.get("schema") != SCHEMA
        or value.get("producer") != producer
        or not isinstance(value.get("identitySha256"), str)
        or SHA256_RE.fullmatch(cast(str, value["identitySha256"])) is None
        or not isinstance(value.get("epoch"), str)
        or len(cast(str, value["epoch"])) != 64
        or any(char not in "0123456789abcdef" for char in cast(str, value["epoch"]))
        or not isinstance(state, str)
        or state not in ("pending", "valid")
        or (state == "pending" and value.get("receiptSha256") is not None)
        or (
            state == "valid"
            and (
                not isinstance(value.get("receiptSha256"), str)
                or SHA256_RE.fullmatch(cast(str, value["receiptSha256"])) is None
            )
        )
    ):
        return None
    return cast(Anchor, value)


def _write(directory: Path, record: Anchor) -> bool:
    path = _anchor_path(directory, cast(str, record.get("producer")))
    try:
        try:
            info = path.lstat()
        except FileNotFoundError:
            info = None
        if info is not None and (
            stat.S_ISLNK(info.st_mode)
            or not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            return False
        temporary = directory / f".{path.name}.{secrets.token_hex(16)}.tmp"
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        with os.fdopen(descriptor, "wb") as output:
            output.write(
                (
                    json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
                ).encode()
            )
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return _read(directory, cast(str, record["producer"])) == record
    except OSError:
        return False
    finally:
        if "temporary" in locals():
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass


def _pending(producer: str, identity_sha256: str, epoch: str | None = None) -> Anchor:
    return {
        "schema": SCHEMA,
        "producer": producer,
        "identitySha256": identity_sha256,
        "epoch": epoch or secrets.token_hex(32),
        "state": "pending",
        "receiptSha256": None,
    }


def prepare(repo: Path, producer: str, identity_sha256: str) -> str | None:
    if producer not in PRODUCERS or SHA256_RE.fullmatch(identity_sha256) is None:
        raise ValueError("invalid local coverage anchor identity")
    directory = coverage_anchor_paths._anchor_directory(repo, create=True)
    if directory is None:
        return None
    current = _read(directory, producer)
    if current is not None and current["identitySha256"] == identity_sha256:
        return cast(str, current["epoch"])
    pending = _pending(producer, identity_sha256)
    if not _write(directory, pending):
        return None
    return cast(str, pending["epoch"])
