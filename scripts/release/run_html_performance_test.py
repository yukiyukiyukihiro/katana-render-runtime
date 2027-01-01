from __future__ import annotations
import run_html_performance_cases_identity_preserves as identity_preserves
import run_html_performance_cases_identity_file as identity_file


class HtmlPerformanceRunnerTest(
    identity_preserves.IdentityPreservesCases,
    identity_file.IdentityFileCases,
):
    pass
