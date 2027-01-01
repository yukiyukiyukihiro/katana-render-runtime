from __future__ import annotations
import os
import subprocess
import tempfile
from pathlib import Path
from mermaid_just_raster_session_contract_cases_support import ROOT
import mermaid_just_raster_session_contract_cases_mermaid_full_comparison_domain_contract_fixture


class MermaidFullComparisonDomainContractCases(mermaid_just_raster_session_contract_cases_mermaid_full_comparison_domain_contract_fixture.MermaidFullComparisonDomainContractFixture):
    def test_full_recipe_selects_distinct_pinned_config_pairs_and_roots(self) -> None:
        env = os.environ.copy()
        env.update(self.values)
        result = subprocess.run(
            [
                "just", "--dry-run", "mermaid-compare-full", "99",
                "tmp/full output", "tmp/official output",
            ],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        expanded = result.stdout + result.stderr
        self.assertIn('en) session_config="$3"; session_sha="$4"; binding_config="$5"; binding_sha="$6"', expanded)
        self.assertIn('ja) session_config="$7"; session_sha="$8"; binding_config="$9"; binding_sha="${10}"', expanded)
        self.assertIn('"${11}/$slug" "*.md" "${12}/$slug"', expanded)
        self.assertIn('_ {} "99" "$session_config_en" "$session_sha_en" "$binding_config_en" "$binding_sha_en" "$session_config_ja" "$session_sha_ja" "$binding_config_ja" "$binding_sha_ja" "$compare_output" "$official_root"', expanded)
        self.assertIn("unset MERMAID_RASTER_SESSION_CONFIG_EN", expanded)
        self.assertIn('MERMAID_RASTER_SESSION_CONFIG="$session_config" MERMAID_RASTER_SESSION_CONFIG_SHA="$session_sha" MERMAID_RASTER_BINDING_CONFIG="$binding_config" MERMAID_RASTER_BINDING_CONFIG_SHA="$binding_sha" just mermaid-compare-prebuilt', expanded)
        for value in (*self.values.values(), "tmp/full output", "tmp/official output"):
            self.assertIn(value, expanded)
        defaults = subprocess.run(
            ["just", "--dry-run", "mermaid-compare-full"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        default_recipe = defaults.stdout + defaults.stderr
        self.assertIn("compare_output='tmp/krr-mermaid-full'", default_recipe)
        self.assertIn("official_root='tmp/krr-mermaid-strict-official'", default_recipe)

    def test_missing_language_config_fails_before_either_child_recipe(self) -> None:
        for missing_language in ("EN", "JA"):
            with self.subTest(missing_language=missing_language), tempfile.TemporaryDirectory() as temporary:
                receipt = Path(temporary) / "build-receipt.json"
                receipt.write_text("{}\n", encoding="utf-8")
                log_dir = Path(temporary) / "logs"
                env = os.environ.copy()
                for name in (*self.values, "MERMAID_RASTER_SESSION_CONFIG", "MERMAID_RASTER_SESSION_CONFIG_SHA", "MERMAID_RASTER_BINDING_CONFIG", "MERMAID_RASTER_BINDING_CONFIG_SHA"):
                    env.pop(name, None)
                env.update(self.values)
                env.update({
                    "MERMAID_RASTER_SESSION_CONFIG": "/caller/shared-session.json",
                    "MERMAID_RASTER_SESSION_CONFIG_SHA": "a" * 64,
                    "MERMAID_RASTER_BINDING_CONFIG": "/caller/shared-binding.json",
                    "MERMAID_RASTER_BINDING_CONFIG_SHA": "b" * 64,
                })
                missing_name = f"MERMAID_RASTER_SESSION_CONFIG_SHA_{missing_language}"
                env.pop(missing_name)
                env["KRR_BUILD_RECEIPT"] = str(receipt)
                env["RUNTIME_UPDATE_LOG_DIR"] = str(log_dir)
                result = subprocess.run(
                    ["just", "mermaid-compare-full", "tests/fixtures/mermaid/en"],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"{missing_language} strict raster session and binding config/SHA are required", result.stderr)
                self.assertFalse(log_dir.exists(), "preflight must fail before starting either language worker")
