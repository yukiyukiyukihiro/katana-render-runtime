from __future__ import annotations
import unittest
import runtime_script_profiles as profiles
import runtime_script_result as result
from runtime_script_result_cases_support import IDENTITY_PARTS


class FixedIdentityCases(unittest.TestCase):
    def test_all_fixed_profile_producers_bind_identity(self) -> None:
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            identity = result.build_identity(producer, "a" * 64)
            self.assertEqual(len(identity), 64)

    def test_identity_is_bound_to_fixed_leaf_and_all_live_inputs(self) -> None:
        identity = result.build_identity(*IDENTITY_PARTS)
        self.assertEqual(len(identity), 64)
        self.assertNotEqual(
            identity,
            result.build_identity(IDENTITY_PARTS[0], "d" * 64),
        )
        with self.assertRaises(result.RuntimeScriptResultError):
            result.build_identity("other", *IDENTITY_PARTS[1:])
