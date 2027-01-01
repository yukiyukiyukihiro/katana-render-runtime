from __future__ import annotations
import json
from unittest.mock import patch
import html_performance_source_reuse_cli as cli
import verify_html_performance_evidence as gate
import performance_source_reuse_cli_cases_reuse_request_fixture


class EligibilityV3Cases(performance_source_reuse_cli_cases_reuse_request_fixture.ReuseRequestFixture):
    def test_binary_bound_kind_preserves_legacy_eligibility_and_requires_revalidation(self) -> None:
        current = {"measuredHead": "old", "eligibleHead": "new",
                   "reuseKind": "binary-bound-product-source-equivalence-v1", "binarySha256": "a" * 64}
        for old_kind in ("test-source-artifact-equivalence-v1",
                         "program-source-artifact-equivalence-v1"):
            old = {**current, "reuseKind": old_kind}
            with patch.object(gate, "verify_source_reuse", return_value=old):
                output = self.output.with_name(old_kind + ".json")
                cli.create_request(self.request, output, self.root)
            before = output.read_bytes()
            with patch.object(gate, "verify_source_reuse", return_value=current):
                self.assertEqual(cli.verify_reuse_request(output, self.root), current)
            self.assertEqual(output.read_bytes(), before)
            with patch.object(gate, "verify_source_reuse", return_value={**current, "binarySha256": "b" * 64}):
                with self.assertRaisesRegex(ValueError, "stored eligibility differs"):
                    cli.verify_reuse_request(output, self.root)
        fresh = self.output.with_name("binary-eligibility.json")
        with patch.object(gate, "verify_source_reuse", return_value=current):
            cli.create_request(self.request, fresh, self.root)
            self.assertEqual(cli.verify_reuse_request(fresh, self.root), current)
            self.output.write_text(json.dumps(self.request))
            with self.assertRaisesRegex(ValueError, "immutable eligibility is required"):
                cli.verify_reuse_request(self.output, self.root)

    def test_v3_reassessment_keeps_original_eligibility_unchanged(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1"}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root)
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v3"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertNotIn("memory_policy_version", verify.call_args_list[0].kwargs)
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v3")

    def test_v3_eligibility_is_reauthenticated_using_its_own_version(self) -> None:
        result = {"measuredHead": "old", "eligibleHead": "new",
                  "reuseKind": "test-source-artifact-equivalence-v1",
                  "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        with patch.object(gate, "verify_source_reuse", return_value=result):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        with patch.object(gate, "verify_source_reuse", return_value=result) as verify:
            self.assertEqual(cli.verify_reuse_request(self.output, self.root), result)
        self.assertEqual(verify.call_args.kwargs["memory_policy_version"], "html-memory-v3")

    def test_v4_reassessment_revalidates_original_v3_first(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1",
                    "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v4"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertEqual(verify.call_args_list[0].kwargs["memory_policy_version"], "html-memory-v3")
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v4")

    def test_v5_reassessment_revalidates_original_v4_first(self) -> None:
        original = {"measuredHead": "old", "eligibleHead": "new",
                    "reuseKind": "test-source-artifact-equivalence-v1",
                    "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        reassessed = {**original, "measuredResult": {"memoryPolicyVersion": "html-memory-v5"}}
        with patch.object(gate, "verify_source_reuse", return_value=original):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v5")
        before = self.output.read_bytes()
        with patch.object(gate, "verify_source_reuse", side_effect=[original, reassessed]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v5"), reassessed)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertEqual(verify.call_args_list[0].kwargs["memory_policy_version"], "html-memory-v4")
        self.assertEqual(verify.call_args_list[1].kwargs["memory_policy_version"], "html-memory-v5")

    def test_same_policy_reuses_one_validation_and_different_policy_reuses_query(self) -> None:
        v3 = {"measuredHead": "old", "eligibleHead": "new",
              "reuseKind": "binary-bound-product-source-equivalence-v1",
              "measuredResult": {"memoryPolicyVersion": "html-memory-v3"}}
        v4 = {**v3, "measuredResult": {"memoryPolicyVersion": "html-memory-v4"}}
        with patch.object(gate, "verify_source_reuse", return_value=v3):
            cli.create_request(self.request, self.output, self.root, memory_policy_version="html-memory-v3")
        with patch.object(gate, "verify_source_reuse", return_value=v3) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v3"), v3)
            self.assertEqual(verify.call_count, 1)
            self.assertTrue(callable(verify.call_args.kwargs["git_query"]))
        with patch.object(gate, "verify_source_reuse", side_effect=[v3, v4]) as verify:
            self.assertEqual(cli.verify_reuse_request(
                self.output, self.root, memory_policy_version="html-memory-v4"), v4)
            self.assertEqual(verify.call_count, 2)
            self.assertIs(verify.call_args_list[0].kwargs["git_query"],
                          verify.call_args_list[1].kwargs["git_query"])
        output_v4 = self.output.with_name("v4.json")
        with patch.object(gate, "verify_source_reuse", return_value=v4):
            cli.create_request(self.request, output_v4, self.root, memory_policy_version="html-memory-v4")
        with patch.object(gate, "verify_source_reuse", return_value=v4) as verify:
            self.assertEqual(cli.verify_reuse_request(
                output_v4, self.root, memory_policy_version="html-memory-v4"), v4)
            self.assertEqual(verify.call_count, 1)

    def test_new_query_logs_are_fresh_and_below_request_parent(self) -> None:
        import produce_html_performance_evidence as producer

        with patch.object(producer, "_make_git_query") as factory:
            with cli._new_git_query(self.output.parent) as first:
                first_path = factory.call_args.args[0]
                with cli._new_git_query(self.output.parent) as second:
                    second_path = factory.call_args.args[0]
                    self.assertIs(first, factory.return_value)
                    self.assertIs(second, factory.return_value)
                    self.assertNotEqual(first_path, second_path)
                    self.assertEqual(first_path.parent, self.output.parent)
                    self.assertEqual(second_path.parent, self.output.parent)
                    self.assertTrue(first_path.is_dir() and second_path.is_dir())
        self.assertFalse(first_path.exists() or second_path.exists())

    def test_query_logs_are_removed_on_validation_failure_and_interrupt(self) -> None:
        for error in (ValueError("pin mismatch"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                with patch.object(gate, "verify_source_reuse", side_effect=error):
                    with self.assertRaises(type(error)):
                        cli.create_request(self.request, self.output, self.root)
                self.assertFalse(self.output.exists())
                self.assertEqual(list(self.tmp.glob("source-reuse-git-*")), [])
