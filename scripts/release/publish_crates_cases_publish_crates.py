from __future__ import annotations
import publish_crates_cases_published_packages_fixture


class PublishCratesCases(publish_crates_cases_published_packages_fixture.PublishedPackagesFixture):
    def test_publishes_current_three_package_release_in_dependency_order(self) -> None:
        result = self.run_publisher(
            "0.4.23",
            [
                "katana-render-runtime",
                "katana-render-runtime-assets",
                "katana-render-runtime-cli",
            ],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.published_packages(),
            ["katana-render-runtime-assets", "katana-render-runtime", "katana-render-runtime-cli"],
        )
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines()[:2],
            ["verify", "metadata --no-deps --format-version 1"],
        )

    def test_historical_release_publishes_its_two_packages(self) -> None:
        result = self.run_publisher(
            "0.4.22", ["katana-render-runtime", "katana-render-runtime-cli"]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.published_packages(),
            ["katana-render-runtime", "katana-render-runtime-cli"],
        )

    def test_current_release_fails_closed_when_assets_package_is_missing(self) -> None:
        result = self.run_publisher(
            "0.4.23", ["katana-render-runtime", "katana-render-runtime-cli"]
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required package missing", result.stderr)
        self.assertEqual(self.published_packages(), [])
        self.assertNotIn("info", self.log.read_text(encoding="utf-8"))

    def test_rejected_publication_target_prevents_all_cargo_attempts(self) -> None:
        result = self.run_publisher(
            "0.4.23",
            ["katana-render-runtime-assets", "katana-render-runtime", "katana-render-runtime-cli"],
            gate_failure=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("release target differs from merged source", result.stderr)
        self.assertEqual(self.log.read_text(encoding="utf-8").splitlines(), ["verify"])
        self.assertEqual(self.published_packages(), [])

    def test_missing_release_verifier_prevents_all_cargo_attempts(self) -> None:
        result = self.run_publisher(
            "0.4.23",
            ["katana-render-runtime-assets", "katana-render-runtime", "katana-render-runtime-cli"],
            missing_verifier=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.published_packages(), [])
