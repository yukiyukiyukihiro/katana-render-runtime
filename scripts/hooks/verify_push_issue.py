#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from push_contract_types import (
    ContractViolation as ContractViolation,
    Issue as Issue,
    _MAX_PROVENANCE_BLOB_BYTES as _MAX_PROVENANCE_BLOB_BYTES,
    is_release_branch as is_release_branch,
)
from push_updates import (
    _read_push_input as _read_push_input,
    parse_push_updates as parse_push_updates,
    pushed_branch_updates as pushed_branch_updates,
)
from push_references import (
    closing_issue_numbers as closing_issue_numbers,
    issue_numbers as issue_numbers,
    parse_commit_messages as parse_commit_messages,
)
from push_path_status import parse_name_status_paths as parse_name_status_paths
from push_contract import (
    _effective_release_issue_numbers as _effective_release_issue_numbers,
    validate_contract as validate_contract,
)
from push_github import _gh_json as _gh_json
from push_pr_history import _pr_commit_messages as _pr_commit_messages
from push_issue_snapshot import referenced_issue_snapshot as referenced_issue_snapshot
from push_pr_changes import _pr_changed_paths as _pr_changed_paths
from push_remote_tree import _git_tree_entries as _git_tree_entries
from push_pr_check import validate_pr_range as validate_pr_range
from push_path_ancestry import _advance_path_state as _advance_path_state, _prove_path_additions as _prove_path_additions
from push_pr_blobs import _pr_blob_bytes as _pr_blob_bytes
from push_git_copies import _native_copy_sources as _native_copy_sources
from push_pr_ancestry import _pr_surviving_paths_at_head as _pr_surviving_paths_at_head
from push_git import (
    _is_ancestor as _is_ancestor,
    _run_git as _run_git,
    push_validation_range_base as push_validation_range_base,
)
from push_remote_urls import (
    _effective_remote_urls as _effective_remote_urls,
    _matching_push_url as _matching_push_url,
    _remote_for_push as _remote_for_push,
    branch_remote as branch_remote,
)
from push_remote_fetch import (
    _bind_remote_default_ref as _bind_remote_default_ref,
    _live_remote_default_head as _live_remote_default_head,
    _parse_remote_default_head as _parse_remote_default_head,
    _run_remote_git as _run_remote_git,
)
from push_local_ancestry import (
    _local_commit_paths as _local_commit_paths,
    _local_path_edge_records as _local_path_edge_records,
    _local_surviving_paths_at_head as _local_surviving_paths_at_head,
)
from push_issue_arguments import push_arguments
from push_branch_check import validate_branch_push


def main() -> int:
    try:
        arguments = push_arguments()
        if arguments is None:
            return 0
        return validate_branch_push(arguments)
    except (ContractViolation, json.JSONDecodeError) as error:
        print(f"Issue contract failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
