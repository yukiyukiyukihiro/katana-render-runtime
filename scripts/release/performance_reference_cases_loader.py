from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
import html_performance_reference as reference


class LoaderCases(unittest.TestCase):
    def test_loader_rejects_edited_original_arm(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            wrapper = Path(temporary) / "wrapper.json"
            wrapper.write_text(json.dumps({
                "schema": "krr-html-performance-reference-parent-v1",
                "role": reference.REFERENCE_ROLE,
                "referenceKind": reference.REFERENCE_KIND,
                "publishedSdk": False,
                "originalArm": "baseline",
                "parentHead": reference.PARENT_HEAD,
            }), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "original reference arm"):
                reference.load_reference_parent_proof(wrapper, Path(temporary))

    def test_loader_rejects_duplicate_wrapper_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            wrapper = Path(temporary) / "wrapper.json"
            wrapper.write_text('{"schema":"x","schema":"y"}', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON keys"):
                reference.load_reference_parent_proof(wrapper, Path(temporary))
