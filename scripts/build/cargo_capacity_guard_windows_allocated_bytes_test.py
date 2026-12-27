"""NTFS の割り当て量取得を OS 境界で検査する。"""

from __future__ import annotations

import ctypes
import importlib
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import windows_allocated_bytes as windows


class AllocatedBytesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.file = self.root / "file"
        self.file.write_bytes(b"x")
        self.api = Mock(side_effect=self.query)
        self.loader = Mock(return_value=SimpleNamespace(GetFileInformationByHandleEx=self.api))
        self.enterContext(patch.object(ctypes, "WinDLL", self.loader, create=True))
        self.size = 4096
        self.crt = Mock()
        self.crt.get_osfhandle.return_value = 2**36
        original = importlib.import_module
        self.enterContext(patch.object(importlib, "import_module",
                                       side_effect=lambda name: self.crt if name == "msvcrt" else original(name)))

    def query(self, handle: int, kind: int, buffer: ctypes.c_void_p, length: int) -> int:
        self.assertEqual((handle, kind, length), (2**36, 1, 24))
        info = ctypes.cast(buffer, ctypes.POINTER(windows._FileStandardInfo)).contents
        info.allocation_size = self.size
        return 1

    def test_real_hard_links_count_once_and_sparse_bytes_can_be_zero(self) -> None:
        os.link(self.file, self.root / "linked")
        self.assertEqual(windows.allocated_bytes(self.root), self.size)
        self.api.assert_called_once()
        self.assertIs(self.api.argtypes[0], ctypes.c_void_p)
        self.size = 0
        self.assertEqual(windows.allocated_bytes(self.file), 0)

    def test_bad_measurements_never_use_logical_length(self) -> None:
        with patch.object(ctypes, "WinDLL", None), self.assertRaisesRegex(OSError, "query unavailable"):
            windows.allocated_bytes(self.root)
        self.size = -1
        with self.assertRaisesRegex(OSError, "invalid allocation"):
            windows.allocated_bytes(self.root)
        self.api.side_effect = None
        self.api.return_value = 0
        with self.assertRaisesRegex(OSError, "FileStandardInfo unavailable"):
            windows.allocated_bytes(self.root)

    def test_identity_changes_rejected(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        for path, label in ((empty, "directory"), (self.file, "file")):
            with self.subTest(label=label), patch.object(os.path, "samestat", return_value=False), \
                    self.assertRaisesRegex(OSError, label + " identity changed"):
                windows.allocated_bytes(path)

    def test_reparse_device_and_kind_rejected_before_query(self) -> None:
        for attributes, device, kind in ((1024, 1, stat.S_IFREG), (0, 2, stat.S_IFREG), (0, 1, stat.S_IFIFO)):
            entry = SimpleNamespace(st_dev=device, st_ino=2, st_mode=kind, st_file_attributes=attributes)
            initial = SimpleNamespace(st_dev=1)
            with patch.object(Path, "lstat", side_effect=[initial, entry]), self.assertRaises(OSError):
                windows.allocated_bytes(self.root)
        self.api.assert_not_called()
