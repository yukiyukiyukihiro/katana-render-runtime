from __future__ import annotations
import unittest
from types import ModuleType
from shear_cases_support import load_gate


class ShearFixtureBase(unittest.TestCase):
    gate: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = load_gate()
