from __future__ import annotations
import unittest
import runtime_script_cache_cli_cases_profile_ensure as profile_ensure
import runtime_script_cache_cli_cases_pilot_diagnostic as pilot_diagnostic
import runtime_script_cache_cli_cases_pilot_key as pilot_key
import runtime_script_cache_cli_cases_key_validation as key_validation
import runtime_script_cache_cli_cases_identity_ensure as identity_ensure
import runtime_script_cache_cli_cases_ensure_fresh as ensure_fresh


class RuntimeScriptCacheCliTests(
    profile_ensure.ProfileEnsureCases,
    pilot_diagnostic.PilotDiagnosticCases,
    pilot_key.PilotKeyCases,
    key_validation.KeyValidationCases,
    identity_ensure.IdentityEnsureCases,
    ensure_fresh.EnsureFreshCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
