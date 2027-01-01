from __future__ import annotations
import unittest
import performance_promotion_cases_promotion_comparison as promotion_comparison
import performance_promotion_cases_promotion_memory_policy as promotion_memory_policy
import performance_promotion_cases_improvement_request as improvement_request
import performance_promotion_cases_promotion_records as promotion_records
import performance_promotion_cases_atomic_update as atomic_update


class PromotionComparisonTest(promotion_comparison.PromotionComparisonCases):
    pass


class PromotionMemoryPolicyTest(promotion_memory_policy.PromotionMemoryPolicyCases):
    pass


class PromotionAtomicityTest(
    improvement_request.ImprovementRequestCases,
    promotion_records.PromotionRecordsCases,
    atomic_update.AtomicUpdateCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
