from __future__ import annotations
import argparse
import contextlib
import io
import logging
import sys
import unittest
from unittest.mock import patch
from collections.abc import Callable
import cargo_capacity_guard as guard
from cargo_capacity_guard_debug_object_ownership import PROGRESS_LOGGER_NAME


class ProgressLoggingCliUnitFixture(unittest.TestCase):
    def _invoke(
        self, options: list[str], action: Callable[[argparse.Namespace], int],
    ) -> tuple[int, str, str, str, str]:
        logger = logging.getLogger(PROGRESS_LOGGER_NAME)
        root = logging.getLogger()
        original = (logger.level, logger.propagate, list(logger.handlers), root.level, list(root.handlers))
        existing_output = io.StringIO()
        root_output = io.StringIO()
        existing_handler = logging.StreamHandler(existing_output)
        logger.handlers[:] = [existing_handler]
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
        root_handler = logging.StreamHandler(root_output)
        root.handlers[:] = [root_handler]
        root.setLevel(logging.INFO)
        stdout = io.StringIO()
        stderr = io.StringIO()
        try:
            with patch.object(sys, "argv", ["cargo_capacity_guard", *options]), \
                    patch("cargo_capacity_guard.run", side_effect=action), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                result = guard.main()
            self.assertEqual(logger.level, logging.NOTSET)
            self.assertTrue(logger.propagate)
            self.assertEqual(logger.handlers, [existing_handler])
            self.assertEqual(root.level, logging.INFO)
            self.assertEqual(root.handlers, [root_handler])
            return result, stdout.getvalue(), stderr.getvalue(), existing_output.getvalue(), root_output.getvalue()
        finally:
            logger.handlers[:] = original[2]
            logger.setLevel(original[0])
            logger.propagate = original[1]
            root.handlers[:] = original[4]
            root.setLevel(original[3])
