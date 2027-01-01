from __future__ import annotations
import subprocess
import unittest
import mermaid_just_raster_session_contract_cases_support as routes_fixture
import mermaid_just_raster_session_contract_cases_mermaid_full_comparison_domain_contract as mermaid_full_comparison_domain_contract


class MermaidJustRasterSessionContractTest(unittest.TestCase):
    routes: tuple[routes_fixture.RasterProducerRoute, ...] = routes_fixture.ROUTES

    def test_external_config_and_sha_keep_exact_shell_arguments_on_all_strict_routes(self) -> None:
        config = str(routes_fixture.ROOT / "tmp" / "external session $MERMAID_RASTER_ARG_CANARY 'single' \"double\".json")
        for route in self.routes:
            with self.subTest(recipe=route.recipe):
                argv = routes_fixture.producer_argv(route, config, routes_fixture.SHA)
                self.assertEqual(routes_fixture.flag_value(argv, route.config_flag), config)
                self.assertEqual(routes_fixture.flag_value(argv, route.sha_flag), routes_fixture.SHA)
                for flag, value in route.required_arguments:
                    self.assertEqual(routes_fixture.flag_value(argv, flag), value)

    def test_unset_environment_keeps_empty_arguments_on_all_strict_routes(self) -> None:
        for route in self.routes:
            with self.subTest(recipe=route.recipe):
                argv = routes_fixture.producer_argv(route, None, None)
                self.assertEqual(routes_fixture.flag_value(argv, route.config_flag), "")
                self.assertEqual(routes_fixture.flag_value(argv, route.sha_flag), "")

    def test_either_unset_external_value_remains_empty(self) -> None:
        config = str(routes_fixture.ROOT / "tmp" / "caller-supplied session.json")
        for route in self.routes:
            for supplied_path, supplied_sha in ((None, routes_fixture.SHA), (config, None)):
                with self.subTest(recipe=route.recipe, path=supplied_path, sha=supplied_sha):
                    argv = routes_fixture.producer_argv(route, supplied_path, supplied_sha)
                    self.assertEqual(routes_fixture.flag_value(argv, route.config_flag), supplied_path or "")
                    self.assertEqual(routes_fixture.flag_value(argv, route.sha_flag), supplied_sha or "")


class MermaidJustRasterComparisonContractTest(MermaidJustRasterSessionContractTest):
    routes = tuple(
        routes_fixture.RasterProducerRoute(
            recipe,
            "scripts/mermaid/reference-compare.ts",
            ("bun", "run"),
            "MERMAID_RASTER_BINDING_CONFIG",
            "MERMAID_RASTER_BINDING_CONFIG_SHA",
            "--raster-binding-config",
            "--raster-binding-config-sha",
            (
                ("--reference-mode", "strictVendorOriginal"),
                ("--reference-scope", "formal"),
            ),
        )
        for recipe in ("mermaid-compare", "mermaid-compare-prebuilt", "mermaid-score-strict")
    )

    def test_score_only_recipe_does_not_render_or_capture(self) -> None:
        result = subprocess.run(
            ["just", "--dry-run", "mermaid-score-strict", "tests/fixtures/mermaid/representative"],
            cwd=routes_fixture.ROOT, capture_output=True, text=True, check=True,
        )
        expanded = result.stdout + result.stderr
        commands = [line.strip() for line in expanded.splitlines() if line.startswith("bun run ")]
        self.assertEqual(len(commands), 1)
        self.assertTrue(commands[0].startswith("bun run scripts/mermaid/reference-compare.ts "))
        self.assertNotIn("scripts/mermaid/rasterize-svg-dir.ts", expanded)
        self.assertNotIn("just mermaid-render-strict", expanded)
        self.assertNotIn("scripts/mermaid/diagram-update.ts", expanded)
        self.assertNotIn("scripts/mermaid/produce_raster_process_evidence.py", expanded)

    def test_existing_each99_threshold_is_preserved_on_both_comparison_routes(self) -> None:
        for route in self.routes:
            with self.subTest(recipe=route.recipe):
                argv = routes_fixture.producer_argv(route, None, None)
                self.assertEqual(routes_fixture.flag_value(argv, "--min-score"), "99")


class MermaidFullComparisonDomainContractTest(
    mermaid_full_comparison_domain_contract.MermaidFullComparisonDomainContractCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
