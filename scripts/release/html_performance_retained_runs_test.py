from __future__ import annotations
import performance_retained_runs_cases_runs_reference as runs_reference
import performance_retained_runs_cases_resume_originals as resume_originals
import performance_retained_runs_cases_reference_retirement as reference_retirement


class RetainedRunsTest(
    runs_reference.RunsReferenceCases,
    resume_originals.ResumeOriginalsCases,
    reference_retirement.ReferenceRetirementCases,
):
    pass
