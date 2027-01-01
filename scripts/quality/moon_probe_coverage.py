from __future__ import annotations

from moon_probe_inputs import (
    ROOT,
    moon_json_object,
)


def validate_root_test_coverage_contract(declared: dict[str, object]) -> None:
    unit = moon_json_object(declared.get("unit-test"))
    coverage = moon_json_object(declared.get("coverage"))
    performance_task = moon_json_object(declared.get("performance-coverage"))
    check = moon_json_object(declared.get("check"))
    assert unit.get("command") == ["just", "root-test-and-coverage"]
    assert unit.get("deps") == ["performance-coverage"]
    assert unit.get("outputs") == [
        "tmp/quality/standalone-performance-coverage/root.json",
        "tmp/quality/standalone-performance-coverage/root-local-result.json",
    ]
    assert unit.get("checks") == [
        {
            "check": "fingerprint",
            "script": "just native-coverage-cache-key root",
            "hash": "stdout",
        }
    ]
    assert coverage.get("command") == ["just", "coverage-result-check"]
    assert coverage.get("deps") == ["unit-test"]
    assert performance_task.get("command") == ["just", "performance-harness-coverage"]
    assert performance_task.get("deps") == ["heavy-native", "check"]
    assert check.get("deps") == [
        "heavy-native",
        "runtime-asset-script-test",
        "automation-contract-test",
        "build-capacity-check",
    ]
    assert performance_task.get("outputs") == [
        "tmp/quality/standalone-performance-coverage/baseline.json",
        "tmp/quality/standalone-performance-coverage/candidate.json",
        "tmp/quality/standalone-performance-coverage/performance-local-result.json",
    ]
    assert performance_task.get("checks") == [
        {
            "check": "fingerprint",
            "script": "just native-coverage-cache-key performance",
            "hash": "stdout",
        }
    ]
    justfile = (ROOT / "Justfile").read_text()
    cache_key_recipe = justfile.split("\nnative-coverage-cache-key producer:\n", 1)[
        1
    ].split("\n\n", 1)[0]
    assert cache_key_recipe.splitlines() == [
        "    just plantuml-install >&2",
        '    CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-key --producer {{quote(producer)}} --moon-fingerprint',
    ]
    assert (
        "unit-test: plantuml-install\n    CARGO_BUILD_JOBS={{quote(JOBS)}} {{CARGO}} nextest run --workspace --all-targets --all-features --locked --no-fail-fast --retries 0 --user-config-file \"{{REPO_ROOT}}/scripts/release/nextest-local-user.toml\"{{NEXTEST_THREAD_ARGS}}"
        in justfile
    )
    assert "root-test-and-coverage: plantuml-install\n" in justfile
    producer = justfile.split("\nroot-test-and-coverage: plantuml-install\n", 1)[
        1
    ].split("\n\n", 1)[0]
    assert producer.splitlines() == [
        '    CARGO={{quote(CARGO)}} CARGO_BUILD_JOBS={{quote(JOBS)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/release/native_nextest_root_coverage.py --repo "{{REPO_ROOT}}"',
    ]
    coverage_recipe = justfile.split("\ncoverage:", 1)[1].split("\n\n", 1)[0]
    coverage_commands = [line for line in coverage_recipe.splitlines() if line]
    assert coverage_commands == [
        "    just performance-harness-coverage",
        "    just root-test-and-coverage",
        "    just coverage-result-check",
    ]
    aggregate = justfile.split("\ncoverage-result-check:\n", 1)[1].split("\n\n", 1)[0]
    assert aggregate.splitlines() == [
        '    python3 scripts/release/native_coverage_local_aggregate.py --repo "{{REPO_ROOT}}"',
    ]
    performance = justfile.split("\nperformance-harness-coverage:\n", 1)[1].split(
        "\n\n", 1
    )[0]
    assert performance.splitlines() == [
        "    CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/hooks/run_locked_command.py --performance-coverage",
    ]
    private_marker = "\n[private]\nperformance-harness-coverage-run:\n"
    assert justfile.count(private_marker) == 1
    performance_run = justfile.split(private_marker, 1)[1].split("\n\n", 1)[0]
    assert performance_run.splitlines() == [
        '    mkdir -p "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage"',
        '    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-begin --producer performance',
        '    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-baseline" python3 scripts/build/cargo_capacity_guard.py --coverage-domain performance-baseline -- {{CARGO}} llvm-cov clean --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --locked',
        '    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-baseline" python3 scripts/build/cargo_capacity_guard.py --coverage-collection-domain performance-baseline -- {{CARGO}} llvm-cov --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --all-targets --no-default-features --features baseline --locked --profile krr-coverage --ignore-filename-regex {{quote(COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX)}} --json --output-path "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage/baseline.json"{{TEST_THREAD_ARGS}}',
        '    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-candidate" python3 scripts/build/cargo_capacity_guard.py --coverage-domain performance-candidate -- {{CARGO}} llvm-cov clean --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --locked',
        '    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-candidate" python3 scripts/build/cargo_capacity_guard.py --coverage-collection-domain performance-candidate -- {{CARGO}} llvm-cov --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --all-targets --no-default-features --features candidate --locked --profile krr-coverage --ignore-filename-regex {{quote(COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX)}} --json --output-path "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage/candidate.json"{{TEST_THREAD_ARGS}}',
        '    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-collect-finish --producer performance --producer-exit 0',
        '    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-collection-validate --producer performance',
    ]
