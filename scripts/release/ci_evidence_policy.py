from __future__ import annotations

import errno
import json
import importlib.util
from pathlib import Path
import re
from collections.abc import Callable
from typing import Any
from urllib import parse, request


_POLICY_SPEC = importlib.util.spec_from_file_location("html_fidelity_policy", Path(__file__).with_name("html_fidelity_policy.py"))


assert _POLICY_SPEC and _POLICY_SPEC.loader


HTML_POLICY = importlib.util.module_from_spec(_POLICY_SPEC)


_POLICY_SPEC.loader.exec_module(HTML_POLICY)


class EvidenceError(RuntimeError):
    """Raised when CI evidence is absent, stale, ambiguous, or malformed."""


class EvidencePendingError(EvidenceError):
    """Raised when CI evidence is valid but the workflow has not completed."""


JsonValue = Any


Fetcher = Callable[[str], JsonValue]


ArtifactFetcher = Callable[[str], bytes]


SnapshotValidator = Callable[[JsonValue], None]


PENDING_EVIDENCE_EXIT = 75


RETRYABLE_HTTP_STATUSES = frozenset({408, 429, 500, 502, 503, 504})


RETRYABLE_SOCKET_ERRNOS = frozenset(
    {
        errno.ECONNABORTED,
        errno.ECONNREFUSED,
        errno.ECONNRESET,
        errno.EHOSTUNREACH,
        errno.ENETDOWN,
        errno.ENETUNREACH,
        errno.ETIMEDOUT,
    }
)


REPOSITORY_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")


SHA_RE = re.compile(r"[0-9a-fA-F]{40}\Z")


RELEASE_HEAD_REF_RE = re.compile(r"release/v\d+\.\d+\.\d+\Z")


WORKFLOW_PATH = ".github/workflows/test-and-build.yml"


IMMUTABLE_BASE_EVIDENCE_FILE = "ci-quality-evidence.json"


MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES = 64 * 1024


MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES = 1024


JOB_NAME = "Test and Build (ubuntu-latest, linux64)"


REQUIRED_STEPS = (
    "Run runtime asset script tests",
    "Run automation contract tests",
    "Run runtime package asset check",
    "Run coverage",
    "Compare HTML against Google Chrome for authorized release phase",
)


class _ArtifactRedirectHandler(request.HTTPRedirectHandler):
    """Prevent the GitHub API bearer token from crossing to artifact storage."""

    def redirect_request(
        self, request_value: request.Request, file_pointer: Any, status_code: int, reason: str, headers: Any, url: str
    ) -> request.Request | None:
        redirected = super().redirect_request(
            request_value, file_pointer, status_code, reason, headers, url
        )
        if redirected is not None and parse.urlsplit(request_value.full_url).netloc != parse.urlsplit(url).netloc:
            redirected.remove_header("Authorization")
        return redirected


def _canonical(value: JsonValue) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise EvidenceError("GitHub API response is not canonical JSON") from exc


def _validate_inputs(
    repository: str, pull_request: int, base_sha: str, head_sha: str, head_ref: str
) -> None:
    if REPOSITORY_RE.fullmatch(repository) is None:
        raise EvidenceError(f"invalid repository: {repository!r}")
    if type(pull_request) is not int or pull_request < 1:
        raise EvidenceError("pull request number must be positive")
    if SHA_RE.fullmatch(base_sha) is None or SHA_RE.fullmatch(head_sha) is None:
        raise EvidenceError("base/head must be 40-character hexadecimal SHAs")
    if RELEASE_HEAD_REF_RE.fullmatch(head_ref) is None and not _is_authorized_html_release95_ref(head_ref):
        raise EvidenceError("head ref must be a stable release branch")


def _is_authorized_html_release95_ref(head_ref: str) -> bool:
    try:
        selection = HTML_POLICY.select_html_policy(HTML_POLICY.workspace_version(), head_ref)
    except ValueError:
        return False
    phase = selection["phase"]
    return isinstance(phase, str) and phase == "release95"
