from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast
from native_nextest_coverage_commands import (
    nextest_arguments, report_arguments, root_coverage_ignore_regex,
)
from coverage_report_policy import CoverageResultError, JsonObject, REPORT_DIRECTORY


def _capacity_guard_module() -> ModuleType:
    build_path = str(Path(__file__).resolve().parents[1] / "build")
    imported = sys.modules.get("cargo_capacity_guard")
    if imported is not None:
        module_path = getattr(imported, "__file__", None)
        if module_path is None or Path(module_path).resolve() != Path(build_path, "cargo_capacity_guard.py"):
            raise CoverageResultError("existing coverage command parser has an unexpected origin")
    else:
        sys.path.insert(0, build_path)
        try:
            imported = importlib.import_module("cargo_capacity_guard")
        except ImportError as error:
            raise CoverageResultError("existing coverage command parser is unavailable") from error
        finally:
            sys.path.remove(build_path)
    return imported


def _coverage_test_only_ignore_regex() -> str:
    value = getattr(_capacity_guard_module(), "COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX", None)
    if not isinstance(value, str):
        raise CoverageResultError("existing coverage source exclusion is unavailable")
    return value


def _coverage_selection() -> Callable[..., tuple[str, Path]]:
    imported = _capacity_guard_module()
    selector = getattr(imported, "coverage_selection", None)
    if not callable(selector):
        raise CoverageResultError("existing coverage command parser is unavailable")
    return cast(Callable[..., tuple[str, Path]], selector)


def _domain_command(root: Path, domain: str, report_name: str, threads: str) -> JsonObject:
    argv = ["cargo", "llvm-cov"]
    if domain == "root":
        argv = ["cargo", *report_arguments(root)]
        just_target = "root-test-and-coverage"
    else:
        feature = domain.removeprefix("performance-")
        argv.extend(["--manifest-path", "scripts/html/performance-harness/Cargo.toml", "--workspace",
                     "--all-targets", "--no-default-features", "--features", feature, "--locked",
                     "--profile", "krr-coverage", "--ignore-filename-regex",
                     _coverage_test_only_ignore_regex(), "--json"])
        just_target = "performance-harness-coverage"
        argv.extend(["--output-path", f"{REPORT_DIRECTORY}/{report_name}"])
        if threads != "default":
            argv.extend(["--", f"--test-threads={threads}"])
    selected = root / "target" / ("llvm-cov-target" if domain == "root" else f"llvm-cov-{domain}")
    environment = {"CARGO_TARGET_DIR": str(root / "target"), "CARGO_LLVM_COV_TARGET_DIR": str(selected),
                   "CARGO_HOME": str(root / "tmp/cargo-home")}
    try:
        # collection と strict の記録は同じcollector argvに束縛し、strict性は行数検証で判定する。
        action, actual_target = _coverage_selection()(root, root / "target", domain, argv, environment,
                                                      collection=True)
    except (OSError, RuntimeError) as error:
        raise CoverageResultError(f"{domain} command fails the existing coverage contract") from error
    if action != ("report" if domain == "root" else "test") or actual_target != selected:
        raise CoverageResultError(f"{domain} command does not select its fixed coverage target")
    manifest_argv = list(argv)
    if domain == "root":
        manifest_argv[manifest_argv.index("--output-path") + 1] = f"{REPORT_DIRECTORY}/{report_name}"
        manifest_argv[manifest_argv.index("--ignore-filename-regex") + 1] = root_coverage_ignore_regex(Path("<REPO>"))
    record: JsonObject = {
        "guardDomain": domain, "justTarget": just_target, "argv": manifest_argv,
        "selectedTarget": str(selected.relative_to(root)),
    }
    if domain == "root":
        test_argv = ["cargo", *nextest_arguments(root, "" if threads == "default" else threads, None)]
        test_argv[test_argv.index("--user-config-file") + 1] = "scripts/release/nextest-local-user.toml"
        record["testScope"] = {
            "initialArgv": test_argv,
            "retry": "authenticated-full-run-uuid",
            "artifacts": "complete-nextest-state-and-llvm-cov-target-trees",
        }
    return record
