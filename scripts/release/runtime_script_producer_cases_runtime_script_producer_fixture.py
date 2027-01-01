from __future__ import annotations
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import runtime_script_producer as producer
import runtime_script_recipe as recipe
import runtime_script_result_verify as result_verify


class RuntimeScriptProducerFixture(unittest.TestCase):
    def _repo(self) -> tempfile.TemporaryDirectory[str]:
        temporary = tempfile.TemporaryDirectory()
        subprocess.run(["git", "init", "--quiet"], cwd=temporary.name, check=True)
        root = Path(temporary.name)
        fixture = root / "scripts/runtime-bundles/one_test.ts"
        fixture.parent.mkdir(parents=True)
        fixture.write_text(
            'import { expect, test } from "bun:test";\n'
            'test("producer", () => expect(1).toBe(1));\n',
            encoding="utf-8",
        )
        return temporary

    def _recipe(self) -> recipe.RuntimeScriptRecipe:
        command = (
            "bun",
            "test",
            "--path-ignore-patterns",
            "tmp/**",
            "./scripts/runtime-bundles/one_test.ts",
        )
        return recipe.RuntimeScriptRecipe(
            "runtime-unused-script-regression-run", "a" * 64, (command,)
        )

    def _run_profile_success(
        self, repo: Path, producer_name: str, test_path: str
    ) -> producer.RuntimeScriptRun:
        fixture = repo / test_path.removeprefix("./")
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(
            'import { expect, test } from "bun:test";\n'
            'test("profile producer", () => expect(1).toBe(1));\n',
            encoding="utf-8",
        )
        command = ("bun", "test", "--path-ignore-patterns", "tmp/**", test_path)
        recipe_value = recipe.RuntimeScriptRecipe(
            f"{producer_name}-run", "a" * 64, (command,)
        )
        run = producer.run_runtime_script(repo, producer_name, "b" * 64, recipe_value)
        receipt_path = repo / run.receipt_path
        self.assertEqual(run.process_exit, 0)
        self.assertEqual(len(run.reports), 1)
        self.assertTrue(
            result_verify.verify_receipt(
                repo, producer_name, run.identity_sha256, run.epoch, receipt_path
            )
        )
        raw = repo / run.raw_log_directory
        self.assertEqual((raw / "group-001-exit.txt").read_text(), "0\n")
        actual_command = json.loads((raw / "group-001-command.json").read_text())["argv"]
        self.assertEqual(actual_command[-2], "--reporter-outfile")
        self.assertRegex(
            actual_command[-1],
            rf"tmp/quality/runtime-script-results/{producer_name}-[0-9a-f]{{64}}-group-001.xml",
        )
        return run
