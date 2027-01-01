import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from raster_process_cases_identity import RasterProcessIdentityTest as RasterProcessIdentityTest
from raster_process_cases_environment import RasterProcessEnvironmentTest as RasterProcessEnvironmentTest


if __name__ == "__main__":
    unittest.main()
