from __future__ import annotations
import unittest
import performance_observer_artifact_cases_paths_relative as paths_relative
import performance_observer_artifact_cases_rejected_runtime as rejected_runtime


class ObserverArtifactTest(
    paths_relative.PathsRelativeCases,
    rejected_runtime.RejectedRuntimeCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
