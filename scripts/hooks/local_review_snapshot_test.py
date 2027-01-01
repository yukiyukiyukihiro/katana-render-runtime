import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from snapshot_cases_origin import RepositoryOriginIdentityTest as RepositoryOriginIdentityTest
from snapshot_cases_selected_remote import SelectedRemoteIdentityTest as SelectedRemoteIdentityTest
from snapshot_cases_replace_refs import ReplaceRefSnapshotTest as ReplaceRefSnapshotTest


if __name__ == "__main__":
    unittest.main()
