from __future__ import annotations
import runtime_script_identity_cases_cli_identity as cli_identity
import runtime_script_identity_cases_execution_snapshot as execution_snapshot
import runtime_script_identity_cases_fixed_leaf as fixed_leaf
import runtime_script_identity_cases_digest_fingerprint as digest_fingerprint
import runtime_script_identity_cases_change_source as change_source


class RuntimeScriptIdentityTests(
    cli_identity.CliIdentityCases,
    execution_snapshot.ExecutionSnapshotCases,
    fixed_leaf.FixedLeafCases,
    digest_fingerprint.DigestFingerprintCases,
    change_source.ChangeSourceCases,
):
    pass
