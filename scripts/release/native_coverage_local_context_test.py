from __future__ import annotations
import unittest
import native_coverage_local_context_cases_inputs_context as inputs_context
import native_coverage_local_context_cases_stage_merge as stage_merge
import native_coverage_local_context_cases_resolved_external as resolved_external
import native_coverage_local_context_cases_dependency_symlink as dependency_symlink
import native_coverage_local_context_cases_dependency_digest as dependency_digest


class LocalCoverageContextTests(
    inputs_context.InputsContextCases,
    stage_merge.StageMergeCases,
    resolved_external.ResolvedExternalCases,
    dependency_symlink.DependencySymlinkCases,
    dependency_digest.DependencyDigestCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
