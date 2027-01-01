from __future__ import annotations

from pathlib import Path
from collections.abc import Mapping

from capacity_coverage_selection import (
    _coverage_nextest_collection_selection, _validate_coverage_environment,
    _validate_test_only_coverage_scope,
)
from capacity_policy import COVERAGE_DOMAINS, COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX
from capacity_root_coverage import _coverage_report_selection


def coverage_selection(root: Path, target: Path, domain: str, command: list[str],
                       environment: Mapping[str, str], *, collection: bool = False) -> tuple[str, Path]:
    if domain not in COVERAGE_DOMAINS or target != root / "target":
        raise RuntimeError("coverage domain requires the canonical aggregate target")
    selected = target / ("llvm-cov-target" if domain == "root" else f"llvm-cov-{domain}")
    if (environment.get("CARGO_TARGET_DIR") != str(target)
            or environment.get("CARGO_LLVM_COV_TARGET_DIR") != str(selected)):
        raise RuntimeError("coverage target environment differs from its fixed domain")
    if any(name in environment for name in ("CARGO_LLVM_COV_BUILD_DIR", "CARGO_BUILD_BUILD_DIR")):
        raise RuntimeError("coverage directory/profile overrides are unsupported")
    words = list(command)
    if words and Path(words[0]).name == "rtk":
        words.pop(0)
        if words and words[0] == "proxy":
            words.pop(0)
    if words[1:3] == ["llvm-cov", "nextest"]:
        if not collection or domain != "root":
            raise RuntimeError("nextest collection is only admitted for the root collection domain")
        return _coverage_nextest_collection_selection(root, target, words, environment)
    if collection and domain == "root" and words[1:3] == ["llvm-cov", "report"]:
        return _coverage_report_selection(root, target, words, environment)
    if len(words) < 2 or Path(words[0]).name != "cargo" or words[1] != "llvm-cov":
        raise RuntimeError("coverage domain requires the fixed Cargo llvm-cov caller")
    words = words[2:]
    action = "clean" if words[:1] == ["clean"] else "test"
    if action == "clean":
        if collection:
            raise RuntimeError("coverage collection requires a test command")
        words = words[1:]
    if "--" in words:
        boundary = words.index("--")
        threads = words[boundary + 1:]
        value = (threads[0].split("=", 1)[1] if len(threads) == 1
                 and threads[0].startswith("--test-threads=") else
                 threads[1] if len(threads) == 2 and threads[0] == "--test-threads" else "")
        if action != "test" or not value.isdecimal() or int(value) < 1:
            raise RuntimeError("unsupported coverage test arguments")
        words = words[:boundary]
    switches = {"--workspace", "--locked"} if action == "clean" else {
        "--workspace", "--locked", "--all-targets", "--all-features", "--no-default-features",
        "--summary-only", "--json",
    }
    if action == "clean" and domain == "root":
        switches.add("--profraw-only")
    values = {"--manifest-path"} if action == "clean" else {
        "--manifest-path", "--features", "--fail-under-lines", "--fail-uncovered-lines",
        "--output-path", "--jobs", "-j", "--profile", "--ignore-filename-regex",
    }
    options: dict[str, str] = {}
    index = 0
    while index < len(words):
        word = words[index]
        key = "--jobs" if word == "-j" else word
        if key in options or word not in switches | values:
            raise RuntimeError("unknown or repeated coverage option")
        value = ""
        if word in values:
            index += 1
            if index >= len(words):
                raise RuntimeError("missing coverage option value")
            value = words[index]
        options[key] = value
        index += 1
    if collection and domain != "root":
        if options.get("--profile") != "krr-coverage":
            raise RuntimeError("coverage collection requires the fixed krr-coverage profile")
    elif "--profile" in options:
        raise RuntimeError("coverage profile override is unsupported outside collection")
    manifest = root / ("Cargo.toml" if domain == "root" else "scripts/html/performance-harness/Cargo.toml")
    manifest_value = options.get("--manifest-path")
    if manifest_value is not None and manifest_value not in {str(manifest), str(manifest.relative_to(root))}:
        raise RuntimeError("coverage manifest differs from its fixed domain")
    required = {"--workspace"}
    if domain != "root":
        required |= {"--manifest-path", "--locked"}
    if action == "test":
        required |= {"--locked", "--all-targets"}
        if collection:
            required |= {"--json", "--output-path"}
            if domain != "root":
                required.add("--profile")
            if "--fail-under-lines" in options or "--fail-uncovered-lines" in options:
                raise RuntimeError("coverage collection must not specify coverage thresholds")
        else:
            required |= {"--fail-under-lines", "--fail-uncovered-lines"}
            if options.get("--fail-under-lines") != "100" or options.get("--fail-uncovered-lines") != "0":
                raise RuntimeError("coverage thresholds must remain 100/0")
        if domain == "root":
            required.add("--all-features")
            if ("--features" in options or "--no-default-features" in options
                    or "--ignore-filename-regex" in options):
                raise RuntimeError("root coverage feature selection differs")
        else:
            required |= {"--no-default-features", "--features"}
            if "--all-features" in options or options.get("--features") != domain.removeprefix("performance-"):
                raise RuntimeError("coverage arm feature selection differs")
            if collection:
                if options.get("--ignore-filename-regex") != COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX:
                    raise RuntimeError("performance coverage requires the fixed test-only source exclusion")
                _validate_test_only_coverage_scope(root)
            elif "--ignore-filename-regex" in options:
                raise RuntimeError("strict performance coverage cannot exclude source files")
        jobs = options.get("--jobs", "1")
        if not jobs.isdecimal() or int(jobs) < 1:
            raise RuntimeError("coverage jobs must be positive")
        if "--output-path" in options:
            output = root / "tmp/quality/standalone-performance-coverage" / f"{domain.removeprefix('performance-')}.json"
            if options["--output-path"] not in {str(output), str(output.relative_to(root))}:
                raise RuntimeError("coverage report differs from its fixed domain")
    if not required.issubset(options):
        raise RuntimeError("coverage command omits required domain options")
    _validate_coverage_environment(root, target, selected, environment, manifest)
    return action, selected
