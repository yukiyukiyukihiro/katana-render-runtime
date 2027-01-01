from __future__ import annotations
import os
import shutil
from pathlib import Path
from unittest.mock import patch
import cargo_capacity_guard_native_cli_observation as observation
from cargo_capacity_guard import JsonObject, _array, _object, _text, inspect
import capacity_native_cli_observation_cases_workspace


class Fixture(capacity_native_cli_observation_cases_workspace.ObservationWorkspace):
    def isolate_rtk(self) -> Path:
        source = shutil.which("rtk", path=self.environment["PATH"])
        if source is None:
            raise AssertionError("RTK fixture provenance unavailable")
        source_path = Path(source).resolve(strict=True)
        isolated = self.tools / "rtk"
        isolated.unlink()
        shutil.copyfile(source_path, isolated)
        isolated.chmod(0o700)
        if isolated.read_bytes() != source_path.read_bytes():
            raise AssertionError("isolated RTK copy differs")
        self.command = [str(isolated), "proxy", "cargo", *observation.BUILD_FLAGS]
        self.environment["CARGO"] = " ".join(observation.cargo_proxy_command(self.environment))
        probe_path = Path(_text(_object(self.request["metadataObservation"], "metadata probe")["path"],
                                "metadata probe path"))
        probe = observation.parse_json(probe_path.read_bytes())
        argv = _array(probe["argv"], "metadata argv")
        argv[0] = str(isolated)
        self.write_json(probe_path, probe)
        self.request["metadataObservation"] = observation.file_record(probe_path)
        self.save_environment_proof()
        return isolated

    def save_environment_proof(self) -> None:
        self.request["environmentSha256"] = observation.environment_digest(self.environment)
        probe_path = Path(_text(_object(self.request["metadataObservation"], "probe")["path"], "probe path"))
        probe = observation.parse_json(probe_path.read_bytes())
        probe["environment"] = self.environment
        probe["environmentSha256"] = self.request["environmentSha256"]
        self.write_json(probe_path, probe)
        self.request["metadataObservation"] = observation.file_record(probe_path)
        self.save_request()

    def admission(self) -> observation.Admission:
        with patch.dict(os.environ, self.full_environment, clear=True):
            return observation.validate_request(self.root, self.command, os.environ)

    def run(self) -> tuple[int, JsonObject]:
        with patch.dict(os.environ, self.full_environment, clear=True):
            admission = observation.validate_request(self.root, self.command, os.environ)
            report = inspect(self.root, self.target, self.state, 2, admission.state_sha256)
            code = observation.observe(admission, self.command, self.root, report,
                                       lambda: inspect(self.root, self.target, self.state, 2, admission.state_sha256))
        return code, observation.parse_json((self.attempt / "observation.json").read_bytes())

    def events(self) -> list[JsonObject]:
        return [{"reason": "compiler-artifact", "package_id": "cli-id", "target": {"name": "krr", "kind": ["bin"],
                 "src_path": str(self.root / "crates/katana-render-runtime-cli/src/main.rs")},
                 "executable": str(self.binary), "filenames": [str(self.binary)], "fresh": False,
                 "features": [], "profile": {"opt_level": "0", "debuginfo": 2, "debug_assertions": True,
                                               "overflow_checks": True, "test": False}},
                {"reason": "build-finished", "success": True}]
