from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_coverage_local_anchor as local_anchor
import native_coverage_result_cases_support as fixture_helpers
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_producer as producer_runner
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
from runtime_script_result_cases_support import JUNIT
from runtime_script_cache_cli_cases_support import IDENTITY, PRODUCER, RECIPE, identity_report


class ProfilePrepareFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        fixture_helpers.initialize_fixture_repository(self.root)

    def prepare_profile_receipt(self, producer: str, identity: str = IDENTITY) -> Path:
        epoch = local_anchor.prepare(self.root, producer, identity)
        if epoch is None:
            raise AssertionError("profile anchor is unavailable")
        directory = self.root / result.RECEIPT_DIRECTORY
        producer_runner._ensure_directory(directory)
        relative = f"{result.RECEIPT_DIRECTORY}/{producer}-current-group-001.xml"
        (self.root / relative).write_bytes(JUNIT)
        receipt_path = directory / f"{producer}.json"
        receipt = result.make_receipt(producer, identity, epoch, [(relative, JUNIT)], 0)
        result.commit_receipt(self.root, producer, identity, epoch, receipt_path, receipt)
        return receipt_path

    def prepare_all_profile_receipts(self) -> dict[str, dict[str, object]]:
        reports = {}
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            self.prepare_profile_receipt(producer)
            reports[producer] = identity_report(producer=producer)
        return reports

    def assert_no_profile_leases(self, *, except_producer: str | None = None) -> None:
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            if producer != except_producer:
                self.assertFalse(
                    (self.root / result.RECEIPT_DIRECTORY / f".{producer}.lease").exists(),
                    f"lease remained for {producer}",
                )

    def git_directory(self) -> Path:
        result = subprocess.run(
            ["git", "rev-parse", "--absolute-git-dir"],
            cwd=self.root,
            check=True,
            text=True,
            capture_output=True,
        )
        return Path(result.stdout.strip())

    def recipe(self) -> recipe_reader.RuntimeScriptRecipe:
        return recipe_reader.RuntimeScriptRecipe(
            recipe_reader.RECIPE_NAME,
            RECIPE,
            (("bun", "test", "--path-ignore-patterns", "tmp/**", "./scripts/runtime-bundles/fixed_test.ts"),),
        )

    def fake_run(
        self, identity: str, receipt_bytes: bytes = b"fresh-success"
    ) -> object:
        def run(
            repo: Path,
            producer: str,
            input_sha256: str,
            recipe: recipe_reader.RuntimeScriptRecipe,
        ) -> producer_runner.RuntimeScriptRun:
            del input_sha256, recipe
            epoch = local_anchor.prepare(repo, producer, identity)
            if epoch is None or not local_anchor.begin_runtime_script(repo, producer, identity, epoch):
                raise AssertionError("fake producer could not prepare anchor")
            self.assertTrue(local_anchor.commit(repo, producer, identity, epoch, receipt_bytes))
            return producer_runner.RuntimeScriptRun(
                producer,
                identity,
                epoch,
                0,
                "tmp/quality/runtime-script-results/raw/run-test",
                f"tmp/quality/runtime-script-results/{producer}.json",
                (),
            )

        return run

    def assert_run_current_rejects_identity_change(
        self,
        before: dict[str, object],
        after: dict[str, object],
        run_identity: str,
    ) -> None:
        with (
            patch.object(
                identity_collector,
                "collect_execution_snapshot",
                side_effect=[before, after],
            ),
            patch.object(
                recipe_reader, "read_runtime_script_recipe", return_value=self.recipe()
            ),
            patch.object(
                producer_runner,
                "run_runtime_script",
                side_effect=self.fake_run(run_identity),
            ),
            self.assertRaisesRegex(
                result.RuntimeScriptResultError, "changed during execution"
            ),
        ):
            cache_cli.run_current(self.root)

        anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
        current = local_anchor._read(anchor_dir, PRODUCER)
        self.assertIsNotNone(current)
        self.assertEqual(current["state"] if current else None, "pending")
        current_epoch = str(current["epoch"] if current else "")
        self.assertFalse(
            local_anchor.verify(
                self.root, PRODUCER, run_identity, current_epoch, b"fresh-success"
            )
        )
