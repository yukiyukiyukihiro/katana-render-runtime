from __future__ import annotations

import re


DEFAULT_FACTOR = 2.0
COVERAGE_DOMAINS = ("root", "performance-baseline", "performance-candidate")
COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX = (
    r"(^|[/\\])scripts[/\\]html[/\\]performance-harness[/\\]src[/\\]"
    r"([^/\\]+[/\\])*[^/\\]+(_tests|_test_support)\.rs$"
)
COVERAGE_DIAGNOSTIC_DOMAINS = ("root",)
CHECK_DOMAINS = COVERAGE_DOMAINS
CLIPPY_DENY_FLAGS = [
    "-D", "warnings", "-D", "clippy::unwrap_used", "-D", "clippy::expect_used",
    "-D", "clippy::todo", "-D", "clippy::unimplemented", "-D", "clippy::dbg_macro",
    "-D", "clippy::panic", "-D", "clippy::wildcard_imports", "-D", "clippy::too_many_lines",
    "-D", "clippy::cognitive_complexity",
]
CAPACITY_METRIC = "unique-inode-allocated-bytes"
CAPACITY_METRIC_VERSION = 1
DIAGNOSTIC_PROFILE_RE = re.compile(
    r"krr-nextest-diagnostic-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}-%4m\.profraw"
)
CANONICAL_UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)
RETRY_PROFILE_RE = re.compile(
    r"krr-nextest-retry-(?P<uuid>[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})-%4m\.profraw"
)
JsonObject = dict[str, object]
SWIFTPM_RELEASE_LIBRARIES = {"apple-cf": "AppleCFBridge", "coretext-rs": "CoreTextBridge"}
SWIFTPM_COVERAGE_TARGETS = frozenset({
    "llvm-cov-target", "llvm-cov-performance-baseline", "llvm-cov-performance-candidate",
})
