from __future__ import annotations

from pathlib import Path
from types import TracebackType
import unittest


ROOT = Path(__file__).resolve().parents[2]


SCHEMA = "krr-release-unittest-results-v1"


_ExceptionInfo = (
    tuple[type[BaseException], BaseException, TracebackType] | tuple[None, None, None]
)


class _RecordedResult(unittest.TextTestResult):
    executed: list[str]
    statuses: dict[str, str]
    unsupported: bool

    def ensure_state(self) -> None:
        if not hasattr(self, "executed"):
            self.executed = []
            self.statuses = {}
            self.unsupported = False

    def startTest(self, test: unittest.case.TestCase) -> None:
        self.ensure_state()
        super().startTest(test)
        identifier = _test_id(test)
        if identifier is None or identifier in self.executed:
            self.unsupported = True
            return
        self.executed.append(identifier)

    def addSuccess(self, test: unittest.case.TestCase) -> None:
        super().addSuccess(test)
        self._record(test, "passed")

    def addSkip(self, test: unittest.case.TestCase, reason: str) -> None:
        super().addSkip(test, reason)
        self._record(test, "skipped")

    def addExpectedFailure(
        self,
        test: unittest.case.TestCase,
        err: _ExceptionInfo,
    ) -> None:
        self.ensure_state()
        super().addExpectedFailure(test, err)
        self.unsupported = True

    def addSubTest(
        self,
        test: unittest.case.TestCase,
        subtest: unittest.case.TestCase,
        err: _ExceptionInfo | None,
    ) -> None:
        self.ensure_state()
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.unsupported = True

    def _record(self, test: unittest.case.TestCase, status: str) -> None:
        self.ensure_state()
        identifier = _test_id(test)
        if identifier is None or identifier in self.statuses:
            self.unsupported = True
            return
        self.statuses[identifier] = status


def _test_id(test: unittest.case.TestCase) -> str | None:
    try:
        identifier = test.id()
    except Exception:
        return None
    if not isinstance(identifier, str) or not identifier or not identifier.isprintable():
        return None
    return identifier


def _roster(suite: unittest.TestSuite) -> tuple[str, ...] | None:
    cases: list[str] = []

    def visit(item: object) -> bool:
        if isinstance(item, unittest.TestSuite):
            return all(visit(child) for child in item)
        if not isinstance(item, unittest.case.TestCase):
            return False
        if bool(getattr(type(item), "__unittest_skip__", False)):
            return False
        identifier = _test_id(item)
        if identifier is None or identifier in cases:
            return False
        cases.append(identifier)
        return True

    return tuple(cases) if visit(suite) and cases else None
