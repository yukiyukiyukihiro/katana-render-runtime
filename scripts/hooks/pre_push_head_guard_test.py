import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from head_guard_cases_index import HeadGuardIndexTest as HeadGuardIndexTest
from head_guard_cases_symlinks import HeadGuardSymlinksTest as HeadGuardSymlinksTest
from head_guard_cases_filters import HeadGuardFiltersTest as HeadGuardFiltersTest
from head_guard_cases_eol import HeadGuardEolTest as HeadGuardEolTest
from head_guard_cases_checkout import HeadGuardCheckoutTest as HeadGuardCheckoutTest


if __name__ == "__main__":
    unittest.main()
