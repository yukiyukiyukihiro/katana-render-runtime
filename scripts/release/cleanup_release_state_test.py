from __future__ import annotations
import unittest
import cleanup_release_state_cases_branch_worktree as branch_worktree
import cleanup_release_state_cases_release_branch as release_branch
import cleanup_release_state_cases_push_url as push_url
import cleanup_release_state_cases_url_audited as url_audited


class CleanupReleaseStateTest(
    branch_worktree.BranchWorktreeCases,
    release_branch.ReleaseBranchCases,
    push_url.PushUrlCases,
    url_audited.UrlAuditedCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
