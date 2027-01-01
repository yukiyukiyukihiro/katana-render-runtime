from __future__ import annotations
from unittest.mock import patch
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_producer as producer_runner
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
import runtime_script_result_verify as result_verify
from runtime_script_cache_cli_cases_support import PRODUCER, identity_report
import runtime_script_cache_cli_cases_profile_prepare_fixture


class RunEnsureFixture(runtime_script_cache_cli_cases_profile_prepare_fixture.ProfilePrepareFixture):
    def run_ensure_after_corrupt_receipt(
        self, postverify_error: str | None
    ) -> tuple[dict[str, object] | None, int, str | None]:
        run_identity = result.build_identity(PRODUCER, "e" * 64)
        postverify = (
            result.RuntimeScriptResultError(postverify_error)
            if postverify_error is not None
            else {"producer": PRODUCER}
        )
        with (
            patch.object(identity_collector, "collect_identity_report", return_value=identity_report(run_identity)),
            patch.object(identity_collector, "collect_execution_snapshot", return_value=identity_report(run_identity)),
            patch.object(recipe_reader, "read_runtime_script_recipe", return_value=self.recipe()),
            patch.object(producer_runner, "run_runtime_script", side_effect=self.fake_run(run_identity)),
            patch.object(
                result_verify,
                "verify_receipt",
                side_effect=[result.RuntimeScriptResultError("corrupt receipt"), postverify],
            ) as verify,
        ):
            try:
                report = cache_cli.ensure_current(self.root)
            except result.RuntimeScriptResultError as error:
                return None, verify.call_count, str(error)
        return report, verify.call_count, None
