from __future__ import annotations
import json
import unittest
import runtime_script_junit as junit
import runtime_script_profiles as profiles
import runtime_script_result as result
from runtime_script_result_cases_support import EPOCH, IDENTITY_PARTS, JUNIT, current_junit_path, junit_path


class JunitCountsCases(unittest.TestCase):
    def test_junit_counts_and_failures_are_read_from_cases(self) -> None:
        self.assertEqual(
            junit.parse_junit(JUNIT),
            {"tests": 2, "failures": 0, "errors": 0, "skipped": 0},
        )
        grouped = (
            b"<testsuites tests='2'><testsuite file='./scripts/runtime-bundles/"
            b"runtime-fragment-loader_test.ts' tests='2'><testcase name='a'/>"
            b"<testcase name='b'/></testsuite></testsuites>"
        )
        self.assertEqual(
            junit.parse_junit(
                grouped,
                ("./scripts/runtime-bundles/runtime-fragment-loader_test.ts",),
            )["tests"],
            2,
        )
        with self.assertRaisesRegex(junit.RuntimeScriptJUnitError, "declared test files"):
            junit.parse_junit(
                grouped,
                ("./scripts/runtime-bundles/runtime-bundle-definitions_test.ts",),
            )
        quality_path = profiles.QUALITY_SCRIPT_PROFILES[
            "runtime-quality-owned-source-inventory"
        ]
        quality_grouped = (
            b"<testsuites tests='2'><testsuite file='"
            + quality_path.encode()
            + b"' tests='2'><testcase name='a'/><testcase name='b'/></testsuite></testsuites>"
        )
        self.assertEqual(
            junit.parse_junit(quality_grouped, (quality_path,))["tests"], 2
        )
        quality_properties = quality_grouped.replace(
            b"><testcase",
            b"><properties><property name='ci' value='true'/>"
            b"<property name='commit' value='pinned'/></properties><testcase",
            1,
        )
        self.assertEqual(
            junit.parse_junit(quality_properties, (quality_path,))["tests"], 2
        )
        invalid_properties = (
            quality_properties.replace(
                b"<property name='ci' value='true'/>", b"<property name='ci'/>"
            ),
            quality_properties.replace(
                b"<property name='ci' value='true'/>",
                b"<property name='ci' value='true'><testcase name='hidden'/></property>",
            ),
            quality_properties.replace(
                b"<property name='commit' value='pinned'/>",
                b"<property name='ci' value='other'/>",
            ),
            quality_properties.replace(
                b"</properties>",
                b"</properties><properties><property name='ci' value='other'/></properties>",
            ),
        )
        for invalid in invalid_properties:
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(junit.RuntimeScriptJUnitError, "suite child shape"):
                    junit.parse_junit(invalid)
        with self.assertRaisesRegex(junit.RuntimeScriptJUnitError, "declared test files"):
            junit.parse_junit(
                quality_grouped,
                (profiles.QUALITY_SCRIPT_PROFILES[
                    "runtime-quality-owned-validation-contract"
                ],),
            )
        unsupported_quality_path = (
            b"<testsuite file='./scripts/quality/unlisted_test.ts'><testcase name='a'/></testsuite>"
        )
        with self.assertRaisesRegex(junit.RuntimeScriptJUnitError, "file path is unsupported"):
            junit.parse_junit(unsupported_quality_path)
        second = JUNIT.replace(b"name='one'", b"name='three'").replace(
            b"name='two'", b"name='four'"
        )
        receipt = result.make_receipt(
            IDENTITY_PARTS[0],
            "d" * 64,
            EPOCH,
            [
                (
                    current_junit_path(IDENTITY_PARTS[0], 1),
                    JUNIT,
                ),
                (
                    current_junit_path(IDENTITY_PARTS[0], 2),
                    second,
                ),
            ],
            0,
        )
        self.assertEqual(len(json.loads(receipt)["junitReports"]), 2)
        current_records = junit.build_current_records(
            [
                (
                    (
                        "tmp/quality/runtime-script-results/"
                        "runtime-unused-script-regression-current-group-001.xml"
                    ),
                    JUNIT,
                )
            ],
            IDENTITY_PARTS[0],
        )
        self.assertEqual(current_records[0]["tests"], 2)
        with self.assertRaises(junit.RuntimeScriptJUnitError):
            junit.build_current_records(
                [(junit_path(IDENTITY_PARTS[0], EPOCH, 1), JUNIT)],
                IDENTITY_PARTS[0],
            )
        failed = JUNIT.replace(b"name='two'/", b"name='two'><failure/></testcase>")
        with self.assertRaises(result.RuntimeScriptResultError):
            result.make_receipt(
                "runtime-unused-script-regression",
                "d" * 64,
                EPOCH,
                [(current_junit_path(IDENTITY_PARTS[0], 1), failed)],
                0,
            )
        with self.assertRaises(result.RuntimeScriptResultError):
            result.make_receipt(
                "runtime-unused-script-regression",
                "d" * 64,
                EPOCH,
                [(current_junit_path(IDENTITY_PARTS[0], 1), JUNIT)],
                1,
            )
        mismatched_count = JUNIT.replace(b"tests='2'", b"tests='3'")
        with self.assertRaises(junit.RuntimeScriptJUnitError):
            junit.parse_junit(mismatched_count)
        with self.assertRaises(junit.RuntimeScriptJUnitError):
            junit.parse_junit(b"<!DOCTYPE x [<!ENTITY e 'x'>]><testsuite/>")
        with self.assertRaises(junit.RuntimeScriptJUnitError):
            junit.parse_junit(
                b"<testsuites tests='1'><testcase name='outside'/></testsuites>"
            )
        nested = (
            b"<testsuites tests='6'><testsuite tests='6'>"
            b"<testsuite file='./scripts/runtime-bundles/inner_a_test.ts' tests='2'>"
            b"<testcase name='a1'/><testcase name='a2'/></testsuite>"
            b"<testsuite file='./scripts/runtime-bundles/inner_b_test.ts' tests='4'>"
            b"<testcase name='b1'/><testcase name='b2'/><testcase name='b3'/><testcase name='b4'/>"
            b"</testsuite></testsuite></testsuites>"
        )
        self.assertEqual(
            junit.parse_junit(
                nested,
                (
                    "./scripts/runtime-bundles/inner_a_test.ts",
                    "./scripts/runtime-bundles/inner_b_test.ts",
                ),
            )["tests"],
            6,
        )
        with self.assertRaisesRegex(junit.RuntimeScriptJUnitError, "declared count"):
            junit.parse_junit(nested.replace(b"<testsuite tests='6'>", b"<testsuite tests='5'>"))
        all_skipped = JUNIT.replace(
            b"<testcase classname='a' name='one'/>",
            b"<testcase classname='a' name='one'><skipped/></testcase>",
        ).replace(
            b"<testcase classname='a' name='two'/>",
            b"<testcase classname='a' name='two'><skipped/></testcase>",
        ).replace(b"tests='2'", b"tests='2' skipped='2'")
        with self.assertRaises(result.RuntimeScriptResultError):
            result.make_receipt(
                IDENTITY_PARTS[0],
                "d" * 64,
                EPOCH,
                [(current_junit_path(IDENTITY_PARTS[0], 1), all_skipped)],
                0,
            )
        with self.assertRaises(junit.RuntimeScriptJUnitError):
            junit.require_output_path(
                junit_path("runtime-asset-script-other", EPOCH, 1),
                ".xml",
                IDENTITY_PARTS[0],
            )
