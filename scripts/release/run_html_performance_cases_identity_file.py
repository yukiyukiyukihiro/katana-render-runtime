from __future__ import annotations
import tempfile
from importlib import metadata
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch
import html_performance_python_identity as identity
from run_html_performance_cases_support import DistributionStub


class IdentityFileCases(unittest.TestCase):
    def test_identity_changes_when_installed_file_bytes_change(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "numpy.bin").write_bytes(b"before")
            (root / "psutil.bin").write_bytes(b"stable")
            (root / "scipy.bin").write_bytes(b"stable")
            (root / "reflink.bin").write_bytes(b"stable")
            numpy = DistributionStub(root, "2.5.4", ("numpy.bin",))
            psutil = DistributionStub(root, "7.2.2", ("psutil.bin",))
            reflink = DistributionStub(root, "0.3.3", ("reflink.bin",))
            scipy = DistributionStub(root, "1.18.1", ("scipy.bin",))
            with patch.object(metadata, "distribution", side_effect=(numpy, psutil, reflink, scipy)):
                before = identity.installed_identity("1.18.1", "2.5.4")
            (root / "numpy.bin").write_bytes(b"after")
            with patch.object(metadata, "distribution", side_effect=(numpy, psutil, reflink, scipy)):
                after = identity.installed_identity("1.18.1", "2.5.4")
            self.assertNotEqual(before, after)
            (root / "reflink.bin").write_bytes(b"changed")
            with patch.object(metadata, "distribution", side_effect=(numpy, psutil, reflink, scipy)):
                changed = identity.installed_identity("1.18.1", "2.5.4")
            self.assertNotEqual(after, changed)
            (root / "psutil.bin").write_bytes(b"changed")
            with patch.object(metadata, "distribution", side_effect=(numpy, psutil, reflink, scipy)):
                psutil_changed = identity.installed_identity("1.18.1", "2.5.4")
            self.assertNotEqual(changed, psutil_changed)

    def test_identity_rejects_missing_inventory_file_and_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            missing_inventory = SimpleNamespace(version="1.18.1", files=None)
            with patch.object(metadata, "distribution", return_value=missing_inventory):
                with self.assertRaisesRegex(RuntimeError, "no installed file inventory"):
                    identity._distribution_identity("scipy", "1.18.1")

            missing_file = DistributionStub(root, "1.18.1", ("missing",))
            with patch.object(metadata, "distribution", return_value=missing_file):
                with self.assertRaisesRegex(RuntimeError, "installed file is unavailable"):
                    identity._distribution_identity("scipy", "1.18.1")

            (root / "present").write_bytes(b"present")
            (root / "link").symlink_to(root / "present")
            symlink = DistributionStub(root, "1.18.1", ("link",))
            with patch.object(metadata, "distribution", return_value=symlink):
                with self.assertRaisesRegex(RuntimeError, "installed file is unavailable"):
                    identity._distribution_identity("scipy", "1.18.1")

    def test_version_mismatch_is_rejected(self) -> None:
        distribution = SimpleNamespace(version="1.0.0", files=())
        with patch.object(metadata, "distribution", return_value=distribution):
            with self.assertRaisesRegex(RuntimeError, "version differs"):
                identity._distribution_identity("scipy", "1.18.1")
            with self.assertRaisesRegex(RuntimeError, "version differs"):
                identity._distribution_identity("reflink-copy", "0.3.3")
