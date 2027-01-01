from __future__ import annotations

import contextlib
import logging
import os
import math
import sys
from pathlib import Path
from collections.abc import Iterator
from typing import TextIO, cast
from cargo_capacity_guard_debug_object_ownership import PROGRESS_LOGGER_NAME

from capacity_policy import JsonObject


def _write_text(stream: TextIO, value: str) -> None:
    try:
        descriptor = stream.fileno()
    except (AttributeError, OSError, ValueError):
        if stream.write(value) != len(value):
            raise OSError("short write while reporting capacity result") from None
        stream.flush()
        return
    was_blocking = os.get_blocking(descriptor)
    try:
        if not was_blocking:
            os.set_blocking(descriptor, True)
        if stream.write(value) != len(value):
            raise OSError("short write while reporting capacity result")
        stream.flush()
    finally:
        if not was_blocking:
            os.set_blocking(descriptor, False)


@contextlib.contextmanager
def _progress_logging(enabled: bool) -> Iterator[None]:
    logger = logging.getLogger(PROGRESS_LOGGER_NAME)
    original_level = logger.level
    original_propagate = logger.propagate
    original_handlers = list(logger.handlers)
    handler = logging.StreamHandler(sys.stderr) if enabled else None
    try:
        logger.setLevel(logging.INFO if enabled else logging.WARNING)
        logger.propagate = False
        logger.handlers[:] = [handler] if handler is not None else []
        yield
    finally:
        logger.handlers[:] = original_handlers
        logger.setLevel(original_level)
        logger.propagate = original_propagate
        if handler is not None:
            handler.close()


def _object(value: object, label: str) -> JsonObject:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise RuntimeError(f"{label} must be a JSON object")
    return cast(JsonObject, value)


def _array(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise RuntimeError(f"{label} must be a JSON array")
    return cast(list[object], value)


def _text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise RuntimeError(f"{label} must be a string")
    return value


def _number(value: object, label: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise RuntimeError(f"{label} must be a finite number")
    return value


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuntimeError(f"{label} must be an integer")
    return value


def _root() -> Path:
    return Path(os.environ.get("CARGO_CAPACITY_GUARD_ROOT", Path(__file__).resolve().parents[2])).resolve()
