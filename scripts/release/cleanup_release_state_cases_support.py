from __future__ import annotations
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parent))


sys.path.insert(0, str(Path(__file__).parents[1]))

from git_fixture_environment import (
    GIT_FIXTURE_ENVIRONMENT as GIT_FIXTURE_ENVIRONMENT,
    isolate_git_fixture_environment as isolate_git_fixture_environment,
)
