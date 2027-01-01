from __future__ import annotations
import performance_memory_evidence_cases_policy_scroll as policy_scroll
import performance_memory_evidence_cases_rss_policy as rss_policy
import performance_memory_evidence_cases_candidate_checks as candidate_checks


class MemoryEvidenceTest(
    policy_scroll.PolicyScrollCases,
    rss_policy.RssPolicyCases,
    candidate_checks.CandidateChecksCases,
):
    pass
