from __future__ import annotations
import unittest
import performance_memory_policy_cases_memory_policy_v4red as memory_policy_v4red
import performance_memory_policy_cases_memory_policy as memory_policy
import performance_memory_policy_cases_memory_policy_v3 as memory_policy_v3
import performance_memory_policy_cases_memory_policy_v4 as memory_policy_v4


class MemoryPolicyV4RedTest(memory_policy_v4red.MemoryPolicyV4RedCases):
    pass


class MemoryPolicyTest(memory_policy.MemoryPolicyCases):
    pass


class MemoryPolicyV3Test(memory_policy_v3.MemoryPolicyV3Cases):
    pass


class MemoryPolicyV4Test(memory_policy_v4.MemoryPolicyV4Cases):
    pass


if __name__ == "__main__":
    unittest.main()
