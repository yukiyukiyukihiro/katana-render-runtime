#!/usr/bin/env python3
"""Verify reusable Ubuntu CI quality evidence for a release pull request."""
from __future__ import annotations

import argparse
import http.client
import json
import os
import subprocess
import sys
from urllib import error, request
from ci_evidence_policy import (
    ArtifactFetcher as ArtifactFetcher, EvidenceError as EvidenceError,
    EvidencePendingError as EvidencePendingError, Fetcher as Fetcher,
    HTML_POLICY as HTML_POLICY, IMMUTABLE_BASE_EVIDENCE_FILE as IMMUTABLE_BASE_EVIDENCE_FILE,
    JOB_NAME as JOB_NAME, JsonValue as JsonValue,
    MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES as MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES,
    MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES as MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES,
    PENDING_EVIDENCE_EXIT as PENDING_EVIDENCE_EXIT,
    RELEASE_HEAD_REF_RE as RELEASE_HEAD_REF_RE, REPOSITORY_RE as REPOSITORY_RE,
    REQUIRED_STEPS as REQUIRED_STEPS, RETRYABLE_HTTP_STATUSES as RETRYABLE_HTTP_STATUSES,
    RETRYABLE_SOCKET_ERRNOS as RETRYABLE_SOCKET_ERRNOS, SHA_RE as SHA_RE,
    SnapshotValidator as SnapshotValidator, WORKFLOW_PATH as WORKFLOW_PATH,
)
from ci_evidence_snapshot import verify_quality_evidence as verify_quality_evidence
from ci_evidence_policy import _ArtifactRedirectHandler


def _is_retryable_url_error(exc: error.URLError) -> bool:
    reason = exc.reason
    if isinstance(reason, (TimeoutError, ConnectionError)):
        return True
    return isinstance(reason, OSError) and reason.errno in RETRYABLE_SOCKET_ERRNOS


def _api_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "katana-render-runtime-ci-quality-evidence",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _api_fetch(path: str) -> JsonValue:
    api_request = request.Request(f"https://api.github.com/{path}", headers=_api_headers())
    try:
        with request.urlopen(api_request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        if exc.code in RETRYABLE_HTTP_STATUSES:
            raise EvidencePendingError("GitHub API is temporarily unavailable") from exc
        raise EvidenceError(f"GitHub API request failed with HTTP status {exc.code}") from exc
    except error.URLError as exc:
        if _is_retryable_url_error(exc):
            raise EvidencePendingError("GitHub API transport is temporarily unavailable") from exc
        raise EvidenceError("GitHub API transport request failed") from exc
    except (
        http.client.IncompleteRead,
        http.client.RemoteDisconnected,
        ConnectionError,
        TimeoutError,
    ) as exc:
        raise EvidencePendingError("GitHub API transport was interrupted") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceError("GitHub API returned malformed JSON") from exc


def _api_download(url: str) -> bytes:
    if not isinstance(url, str) or not url.startswith("https://api.github.com/"):
        raise EvidenceError("CI immutable base evidence download URL is invalid")
    try:
        opener = request.build_opener(_ArtifactRedirectHandler())
        with opener.open(request.Request(url, headers=_api_headers()), timeout=20) as response:
            data = response.read(MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES + 1)
    except error.HTTPError as exc:
        if exc.code in RETRYABLE_HTTP_STATUSES:
            raise EvidencePendingError("CI immutable base evidence is temporarily unavailable") from exc
        raise EvidenceError(f"CI immutable base evidence download failed with HTTP status {exc.code}") from exc
    except error.URLError as exc:
        if _is_retryable_url_error(exc):
            raise EvidencePendingError("CI immutable base evidence transport is temporarily unavailable") from exc
        raise EvidenceError("CI immutable base evidence transport failed") from exc
    except (http.client.IncompleteRead, http.client.RemoteDisconnected, ConnectionError, TimeoutError) as exc:
        raise EvidencePendingError("CI immutable base evidence transport was interrupted") from exc
    if not isinstance(data, bytes):
        raise EvidenceError("CI immutable base evidence response is not bytes")
    if len(data) > MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES:
        raise EvidenceError("CI immutable base evidence archive is too large")
    return data


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pull-request", required=True, type=int)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument(
        "--head-ref",
        default=os.environ.get("GITHUB_HEAD_REF"),
        help="Expected release branch; defaults to GitHub Actions GITHUB_HEAD_REF",
    )
    parser.add_argument("--workflow", default=WORKFLOW_PATH)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.head_ref is None:
            raise EvidenceError("expected release head ref is required")
        HTML_POLICY.assert_head_source_binding(args.head_sha)
        selection = HTML_POLICY.select_html_policy(HTML_POLICY.workspace_version(), args.head_ref)
        evidence = verify_quality_evidence(
            _api_fetch,
            _api_download,
            repository=args.repository,
            pull_request=args.pull_request,
            base_sha=args.base_sha,
            head_sha=args.head_sha,
            head_ref=args.head_ref,
            workflow=args.workflow,
            html_policy=selection,
        )
    except EvidencePendingError as exc:
        print(f"CI quality evidence verification is pending: {exc}", file=sys.stderr)
        return PENDING_EVIDENCE_EXIT
    except (EvidenceError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"CI quality evidence verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": "verified", **evidence}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
