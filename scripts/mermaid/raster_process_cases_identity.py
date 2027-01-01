from __future__ import annotations
import json
import produce_raster_process_evidence as producer
from raster_process_cases_fixture import RasterProcessFixtureBase


class RasterProcessIdentityTest(RasterProcessFixtureBase):
    def test_binds_direct_owner_and_keeps_collector_reap_separate(self) -> None:
        # 1770000000.000000 is intentionally outside the actual wall interval; use current time.
        start_identity = f"{self.started_ns // 1_000_000_000}.{(self.started_ns // 1_000) % 1_000_000:06d}"
        self.browser_start = start_identity
        self.run_binding(self.owner_result())
        document = json.loads((self.attempt / "raster-process-evidence.json").read_text())
        self.assertEqual(document["browserProcess"]["producerPid"], 101)
        self.assertIs(document["browserProcess"]["reaped"], True)
        self.assertIs(document["descendantClosureProved"], False)

    def test_rejects_pid_start_exit_reap_raw_fd_and_collector_mixup(self) -> None:
        mutations = ("pid", "start", "exit", "missing-exit", "reap", "missing-reap", "raw-fd", "collector")
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.setUp()
                start_identity = f"{self.started_ns // 1_000_000_000}.{(self.started_ns // 1_000) % 1_000_000:06d}"
                self.browser_pid = 999 if mutation == "pid" else 101
                self.browser_start = "1.000000" if mutation == "start" else start_identity
                self.collector_reaped = mutation != "collector"
                result = self.owner_result(exit_code=1 if mutation == "exit" else 0,
                                           reaped=mutation != "reap", raw_fds_closed=mutation != "raw-fd")
                if mutation == "missing-exit":
                    result.observation.pop("actualExit")
                if mutation == "missing-reap":
                    result.observation.pop("reaped")
                with self.assertRaisesRegex((RuntimeError, ValueError), ".+"):
                    self.run_binding(result)

    def test_controlled_official_command_has_no_markdown_rewrite(self) -> None:
        command = producer._known_command(
            self.repo_root, producer._load_session(self.config, str(self.config_sha)),
            self.config, str(self.config_sha), "official", self.executable, self.root,
            self.root, self.root / "output", "*.md", self.executable, self.executable,
        )
        self.assertNotIn("--markdown-output", command)

    def test_strict_reference_recipe_uses_formal_evidence_producer(self) -> None:
        justfile = (self.repo_root / "Justfile").read_text()
        recipe = justfile.split(
            "mermaid-reference-strict fixtures output=", maxsplit=1
        )[1].split("\n\n", maxsplit=1)[0]
        for required in (
            "scripts/mermaid/produce_raster_process_evidence.py",
            "--config {{quote(MERMAID_RASTER_SESSION_CONFIG)}}",
            "--config-sha256 {{quote(MERMAID_RASTER_SESSION_CONFIG_SHA)}}",
            "--role official",
            '--bun "$(command -v bun)"',
            "--fixtures {{quote(fixtures)}}",
            "--input {{quote(fixtures)}}",
            "--output {{quote(output)}}",
            "--fixture-glob '*.md'",
            "--mermaid-js {{quote(MERMAID_JS)}}",
            "--mermaid-zenuml-js {{quote(MERMAID_ZENUML_JS)}}",
        ):
            with self.subTest(argument=required):
                self.assertIn(required, recipe)
        self.assertNotIn("diagram-update.ts", recipe)
