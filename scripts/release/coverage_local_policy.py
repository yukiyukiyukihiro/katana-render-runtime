from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import cast
import native_coverage_result as coverage_result
from coverage_local_sources import (
    JsonObject, LOCAL_CONTEXT_SCHEMA, LOCAL_HOST_KEYS, LOCAL_TOOL_KEYS, LocalCoverageError,
    REPORT_NAMES, SAFE_REASON_RE, SHA256_RE, _digest, _producer_domains,
)


def _local_context(repo: Path) -> JsonObject:
    try:
        module = importlib.import_module("native_coverage_local_context")
        context = module.collect_local_context(repo)
    except (ImportError, OSError, ValueError) as error:
        raise LocalCoverageError(
            "live local coverage context is unavailable"
        ) from error
    if (
        not isinstance(context, dict)
        or set(context)
        != {
            "schema",
            "cacheable",
            "missReasons",
            "host",
            "tools",
            "environmentSha256",
            "resourcesSha256",
            "hostContextSha256",
        }
        or context.get("schema") != LOCAL_CONTEXT_SCHEMA
        or type(context.get("cacheable")) is not bool
        or not isinstance(context.get("missReasons"), list)
        or any(
            not isinstance(item, str) or SAFE_REASON_RE.fullmatch(item) is None
            for item in context["missReasons"]
        )
    ):
        raise LocalCoverageError("live local coverage context has an invalid schema")
    host = context.get("host")
    tools = context.get("tools")
    if (
        not isinstance(host, dict)
        or set(host) != LOCAL_HOST_KEYS
        or any(not isinstance(value, str) or not value for value in host.values())
        or not isinstance(tools, dict)
        or set(tools) != LOCAL_TOOL_KEYS
        or any(not isinstance(value, str) or not value for value in tools.values())
    ):
        raise LocalCoverageError(
            "live local coverage context has invalid host or tool identity"
        )
    for key in ("environmentSha256", "resourcesSha256", "hostContextSha256"):
        if (
            not isinstance(context.get(key), str)
            or SHA256_RE.fullmatch(context[key]) is None
        ):
            raise LocalCoverageError(
                f"live local coverage context has an invalid {key}"
            )
    if context["cacheable"] is True and context["missReasons"]:
        raise LocalCoverageError("cacheable local context contains miss reasons")
    if context["cacheable"] is False and not context["missReasons"]:
        raise LocalCoverageError(
            "non-cacheable local context must explain the cache miss"
        )
    digest_input = {
        key: value for key, value in context.items() if key != "hostContextSha256"
    }
    if context["hostContextSha256"] != _digest(digest_input):
        raise LocalCoverageError(
            "live local coverage context digest does not match its fields"
        )
    return cast(JsonObject, context)


def _threads() -> str:
    value = os.environ.get("TEST_THREADS", "1")
    if value == "":
        return "default"
    if value != "default" and (not value.isdecimal() or int(value) < 1):
        raise LocalCoverageError("TEST_THREADS must be positive or empty")
    return value


def _fixed_coverage_policy() -> None:
    if os.environ.get("COVERAGE_MIN_LINES", "100") != "100":
        raise LocalCoverageError("COVERAGE_MIN_LINES must remain 100")
    if os.environ.get("COVERAGE_MAX_UNCOVERED_LINES", "0") != "0":
        raise LocalCoverageError("COVERAGE_MAX_UNCOVERED_LINES must remain 0")


def _commands(repo: Path, producer: str) -> list[JsonObject]:
    threads = _threads()
    return [
        {
            "domain": domain,
            **coverage_result._domain_command(
                repo,
                domain,
                REPORT_NAMES[domain],
                threads,
            ),
        }
        for domain in _producer_domains(producer)
    ]


def _collection_report_records(repo: Path, producer: str) -> list[JsonObject]:
    threads = _threads()
    return [
        {"domain": domain, **coverage_result._collection_report_record(repo, domain, threads)}
        for domain in _producer_domains(producer)
    ]


def _execution_environment_digest() -> str:
    keys = (
        "CARGO",
        "RTK",
        "RUSTFLAGS",
        "TEST_THREADS",
        "CARGO_BUILD_JOBS",
        "CARGO_HOME",
        "CARGO_TARGET_DIR",
        "CARGO_LLVM_COV_TARGET_DIR",
    )
    values = {key: os.environ.get(key) for key in keys}
    return _digest(values)
