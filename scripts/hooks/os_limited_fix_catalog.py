"""OS限定検証の結果カタログ解析。"""

from __future__ import annotations

import json
import os
import re


def selected(environment: str, pattern: re.Pattern[str]) -> list[str]:
    value: object = json.loads(os.environ.get(environment, "[]"))
    if not isinstance(value, list) or not value or not all(
            isinstance(item, str) and pattern.fullmatch(item) for item in value):
        raise ValueError(f"{environment} must be a nonempty JSON list of exact cases")
    cases = [str(item) for item in value]
    if len(set(cases)) != len(cases):
        raise ValueError(f"{environment} contains duplicate cases")
    return cases


def verify_rust_cases(observed: str, cases: list[str]) -> None:
    raw = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", observed)
    passed = re.findall(r"(?m)^\s*PASS\s+\[\s*[\d.]+s\]\s+\(\s*\d+/\d+\)\s+\S+\s+(\S+)\s*$", raw)
    if sorted(passed) != sorted(cases):
        raise ValueError("nextest PASS catalog does not match exact requested cases")


def verify_bun_tests(observed: str) -> None:
    counts = {
        label: int(value)
        for value, label in re.findall(r"(?m)^\s*([0-9]+)\s+(pass|fail|skip|todo)\b", observed)
    }
    if counts.get("pass", 0) == 0:
        raise ValueError("Bun did not execute a passing test")
    for label in ("fail", "skip", "todo"):
        if counts.get(label, 0) != 0:
            raise ValueError(f"Bun reported non-passing {label} tests")


def verify_python_cases(observed: str, cases: list[str]) -> None:
    result_pattern = re.compile(
        r"(?m)^\s*\S+ \(([^)]+)\) \.\.\. (ok|FAIL|ERROR|skipped|expected failure|unexpected success)\s*$"
    )
    results = result_pattern.findall(observed)
    passed = [case for case, status in results if status == "ok"]
    if sorted(passed) != sorted(cases) or len(results) != len(cases):
        raise ValueError("Python unittest result catalog does not match exact passing cases")
    count = re.search(r"(?m)^Ran ([0-9]+) tests? in ", observed)
    if count is None or int(count.group(1)) != len(cases):
        raise ValueError("Python unittest did not report its executed test count")
    if re.search(r"(?m)^OK\s*$", observed) is None:
        raise ValueError("Python unittest did not complete with an exact passing result")
