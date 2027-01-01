from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from reuse_frozen_ci import FROZEN_RELEASE_CI_CHANGES, frozen_release_ci_change
from reuse_program_inputs import GitBytes, Records
from reuse_source_selection import _reviewed_parse5_cohort
from reuse_tooling_records import _RELEASE_TOOLING_PAIRS, _SENTINELS, _TEST_ANCHORS, _TEST_COHORT
from reuse_validation_changes import FROZEN_RELEASE_MEASURED_HEAD


def _specific_source_changes(
    root: Path, measured_head: str, current: Records, measured: Records,
    old_modes: Mapping[str, str], new_modes: Mapping[str, str], git_bytes: GitBytes,
    *, allow_test_changes: bool, same_binary_rust: bool = False,
) -> tuple[set[str], set[str]]:
    """今回のHTML test、release文書と補助ツールの厳密な差分だけを認証する。"""
    parent = "crates/katana-render-runtime/src/renderer/backends/html_interactive/session.rs"
    child = "crates/katana-render-runtime/src/renderer/backends/html_interactive/session_resource_reuse_tests.rs"
    document = "docs/release.md"
    approved: set[str] = set()
    added_tests: set[str] = set()
    if same_binary_rust and _reviewed_parse5_cohort(
        root, measured_head, current, measured, old_modes, new_modes, git_bytes,
    ):
        approved.update(("package.json", "bun.lock"))

    if measured_head == FROZEN_RELEASE_MEASURED_HEAD and all(
        frozen_release_ci_change(path, measured.get(path), current.get(path),
                                 old_modes.get(path), new_modes.get(path))
        for path in FROZEN_RELEASE_CI_CHANGES
    ):
        approved.update(FROZEN_RELEASE_CI_CHANGES)
        added_tests.update(path for path, (old, _) in FROZEN_RELEASE_CI_CHANGES.items() if old is None)

    release_tooling_pairs = _RELEASE_TOOLING_PAIRS.copy()
    if measured_head == FROZEN_RELEASE_MEASURED_HEAD:
        release_tooling_pairs[".github/workflows/test-and-build.yml"] = (
            "951967556058f38556ff04ceaaed3fdf1b57dad015ad893ee2b3ab42b7c5a0ac",
            "58d2f2be83743292f924fe8fcf583e0cffc3bf2c65026d5a8db8241f9ee8f908",
        )
        release_tooling_pairs["scripts/release/local_macos_evidence.py"] = (
            "71907038074a7059c12cfb01c8be71d538e92771458459dcd43f253fcabbc169",
            "d37b960ec672d670ba388633a43338d6be9396314ffcc7d4efefee14f6564698",
        )
        release_tooling_pairs[".github/workflows/release.yml"] = (
            "c62e9805030bf7f4f94e6af83ee2a62da042e738106208fed6f59ec0ecb0f504",
            "e355b5be38f4dd91a3ab417cabf055165a6d5891ae7cfe3ad4f616630fca4c01",
        )
    for path, (expected_old, expected_new) in release_tooling_pairs.items():
        if path in approved:
            continue
        if measured.get(path) == current.get(path):
            continue
        if (path not in measured or path not in current or old_modes.get(path) != "100644"
                or new_modes.get(path) != "100644"):
            raise ValueError("release tooling membership or mode differs")
        old_bytes = git_bytes(("show", measured_head + ":" + path))
        new_bytes = (root / path).read_bytes()
        if (hashlib.sha256(old_bytes).hexdigest() != expected_old
                or hashlib.sha256(new_bytes).hexdigest() != expected_new
                or measured[path] != (expected_old, len(old_bytes))
                or current[path] != (expected_new, len(new_bytes))):
            raise ValueError("release tooling source delta differs")
        approved.add(path)

    if document not in approved and measured.get(document) != current.get(document):
        if document not in measured or document not in current:
            raise ValueError("release document membership differs")
        old_document = git_bytes(("show", measured_head + ":" + document))
        new_document = (root / document).read_bytes()
        removed = b'- \x60Test and Build (macos-15-intel, mac-x64)\x60\n'
        old_sha = hashlib.sha256(old_document).hexdigest()
        new_sha = hashlib.sha256(new_document).hexdigest()
        frozen_release_procedure = (old_sha, new_sha) == (
            "992bc0f65d53ca2cf061f3790942b16ebf6f99e5675fbe0d96d55d621e2959c9",
            "84922036a7eca6b5de0c5e8a10d0224a0e9db502200dbd8988f21380ad5b614b",
        )
        removed_intel_runner = (old_sha == "1a740b364aaf0ebacd59d1969d3a73313547917a9223a8d96c4c9531900542ab"
                                and old_document.count(removed) == 1
                                and old_document.replace(removed, b"", 1) == new_document)
        if (measured[document] != (old_sha, len(old_document))
                or current[document] != (new_sha, len(new_document))
                or old_modes.get(document) != "100644" or new_modes.get(document) != "100644"
                or not (frozen_release_procedure or removed_intel_runner)):
            raise ValueError("release document delta differs")
        approved.add(document)

    if not same_binary_rust and (measured.get(parent) != current.get(parent) or measured.get(child) != current.get(child)):
        if (not allow_test_changes or child in measured or child not in current
                or parent not in measured or parent not in current
                or old_modes.get(parent) != "100644" or new_modes.get(parent) != "100644"
                or child in old_modes or new_modes.get(child) != "100644"):
            raise ValueError("HTML test membership or mode differs")
        old_parent = git_bytes(("show", measured_head + ":" + parent))
        new_parent = (root / parent).read_bytes()
        test_bytes = (root / child).read_bytes()
        suffix = b'\n#[cfg(test)]\n#[path = "session_resource_reuse_tests.rs"]\nmod resource_reuse_tests;\n'
        old_sha = hashlib.sha256(old_parent).hexdigest()
        new_sha = hashlib.sha256(new_parent).hexdigest()
        test_sha = hashlib.sha256(test_bytes).hexdigest()
        if (old_sha != "d48356aab76a79a8e634395775d5deb2da5178a2f63a108c6c33164371615548"
                or measured[parent] != (old_sha, len(old_parent))
                or current[parent] != (new_sha, len(new_parent))
                or new_parent != old_parent + suffix
                or test_sha != "f2d210b9e8c536aad4ba67f05f23a5a9d79b3caab08ce56d2417cb960da93227"
                or current[child] != (test_sha, len(test_bytes))):
            raise ValueError("HTML test source delta differs")
        approved.update((parent, child))
        added_tests.add(child)

    if not same_binary_rust and any(path not in measured and path in current for path in _SENTINELS):
        if not allow_test_changes:
            raise ValueError("test-only cohort is not enabled")
        for path, (before, after) in _TEST_COHORT.items():
            if (measured.get(path) != before or current.get(path) != after
                    or old_modes.get(path) != ("100644" if before is not None else None)
                    or new_modes.get(path) != "100644"):
                raise ValueError("test-only cohort membership, mode or record differs")
            data = (root / path).read_bytes()
            if (hashlib.sha256(data).hexdigest(), len(data)) != after:
                raise ValueError("test-only cohort current bytes differ")
            if before is not None:
                data = git_bytes(("show", measured_head + ":" + path))
                if (hashlib.sha256(data).hexdigest(), len(data)) != before:
                    raise ValueError("test-only cohort measured bytes differ")
        for path, expected in _TEST_ANCHORS.items():
            if (measured.get(path) != expected or current.get(path) != expected
                    or old_modes.get(path) != "100644" or new_modes.get(path) != "100644"):
                raise ValueError("test-only cohort anchor differs")
            old_data = git_bytes(("show", measured_head + ":" + path))
            new_data = (root / path).read_bytes()
            if ((hashlib.sha256(old_data).hexdigest(), len(old_data)) != expected
                    or (hashlib.sha256(new_data).hexdigest(), len(new_data)) != expected):
                raise ValueError("test-only cohort anchor bytes differ")
        approved.update(_TEST_COHORT)
        added_tests.update(path for path, (before, _) in _TEST_COHORT.items() if before is None)

    return approved, added_tests
