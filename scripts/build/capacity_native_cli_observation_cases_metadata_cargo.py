from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as observation
from cargo_capacity_guard import _array, _object, _text
from capacity_native_cli_observation_cases_support import Fixture


class MetadataCargoCases(unittest.TestCase):
    def test_metadata_package_target_and_probe_negative_variants(self) -> None:
        for variation in ("name", "id", "manifest", "duplicate", "target-name", "kind", "source", "nonce", "exit", "environment"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                pin = _object(fixture.request["metadata"], "metadata")
                path = Path(_text(pin["path"], "metadata path"))
                metadata = observation.parse_json(path.read_bytes())
                package = _object(_array(metadata["packages"], "packages")[0], "package")
                target = _object(_array(package["targets"], "targets")[0], "target")
                probe_path = Path(_text(_object(fixture.request["metadataObservation"], "probe")["path"], "probe path"))
                probe = observation.parse_json(probe_path.read_bytes())
                if variation in ("name", "id", "manifest"):
                    package[{"manifest": "manifest_path"}.get(variation, variation)] = "wrong"
                elif variation == "duplicate":
                    _array(metadata["packages"], "packages").append(dict(package))
                elif variation == "target-name":
                    target["name"] = "other"
                elif variation == "kind":
                    target["kind"] = ["lib"]
                elif variation == "source":
                    target["src_path"] = "/other"
                else:
                    probe[{"nonce": "attemptToken", "exit": "actualExit", "environment": "environment"}[variation]] = {
                        "nonce": "b" * 64, "exit": 1, "environment": {"PATH": "wrong"}}[variation]
                fixture.write_json(path, metadata)
                fixture.request["metadata"] = observation.file_record(path)
                probe["stdout"] = fixture.request["metadata"]
                fixture.write_json(probe_path, probe)
                fixture.request["metadataObservation"] = observation.file_record(probe_path)
                fixture.save_request()
                with self.assertRaises(RuntimeError):
                    fixture.admission()

    def test_cargo_events_reject_invalid_streams_from_valid_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            admission = fixture.admission()
            self.assertEqual(observation.cargo_events(b"\n".join(json.dumps(event).encode() for event in fixture.events()), admission)[0]["fresh"], False)
            for variation in ("duplicate", "missing", "nonterminal", "failed", "fresh", "kind", "src", "binary", "package", "json"):
                with self.subTest(variation=variation):
                    events = fixture.events()
                    if variation == "duplicate":
                        events.insert(0, dict(events[0]))
                    elif variation == "missing":
                        events.pop(0)
                    elif variation == "nonterminal":
                        events.append({"reason": "compiler-message"})
                    elif variation == "failed":
                        events[-1]["success"] = False
                    elif variation in ("kind", "src"):
                        _object(events[0]["target"], "target")[{"src": "src_path"}.get(variation, variation)] = "wrong"
                    elif variation != "json":
                        events[0][{"binary": "executable", "package": "package_id"}.get(variation, variation)] = 1
                    raw = b"\n".join(json.dumps(event).encode() for event in events)
                    if variation == "json":
                        raw += b"\nnot-json"
                    with self.assertRaises(RuntimeError):
                        observation.cargo_events(raw, admission)

    def test_review_feature_and_profile_counterexamples_reject_from_valid_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            admission = fixture.admission()
            self.assertEqual(admission.expected_features, ())
            baseline = fixture.events()
            observation.cargo_events(b"\n".join(json.dumps(event).encode() for event in baseline), admission)
            for variation in ("missing-features", "unauthorized-features", "boolean-features",
                              "missing-profile", "boolean-profile", "test-profile"):
                with self.subTest(variation=variation):
                    events = fixture.events()
                    artifact = events[0]
                    if variation.startswith("missing-"):
                        artifact.pop(variation.removeprefix("missing-"))
                    elif variation == "unauthorized-features":
                        artifact["features"] = ["unauthorized"]
                    elif variation.startswith("boolean-"):
                        artifact[variation.removeprefix("boolean-")] = True
                    else:
                        _object(artifact["profile"], "profile")["test"] = True
                    with self.assertRaises(RuntimeError):
                        observation.cargo_events(b"\n".join(json.dumps(event).encode() for event in events), admission)

    def test_cargo_profile_documented_types_and_non_test_are_strict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            for debug in (None, 0, 1, 2, "line-directives-only", "line-tables-only"):
                with self.subTest(debug=debug):
                    artifact = fixture.events()[0]
                    _object(artifact["profile"], "profile")["debuginfo"] = debug
                    observation.validate_cli_artifact_configuration(artifact, ())
            for field, value in (("opt_level", True), ("opt_level", 0), ("opt_level", "invalid"),
                                 ("debuginfo", True), ("debuginfo", 3), ("debuginfo", "full"),
                                 ("debug_assertions", 1), ("overflow_checks", "true"), ("test", 0),
                                 ("unknown", True)):
                with self.subTest(field=field, value=value):
                    artifact = fixture.events()[0]
                    _object(artifact["profile"], "profile")[field] = value
                    with self.assertRaises(RuntimeError):
                        observation.validate_cli_artifact_configuration(artifact, ())
            for field in ("opt_level", "debuginfo", "debug_assertions", "overflow_checks", "test"):
                with self.subTest(missing=field):
                    artifact = fixture.events()[0]
                    _object(artifact["profile"], "profile").pop(field)
                    with self.assertRaises(RuntimeError):
                        observation.validate_cli_artifact_configuration(artifact, ())
            for features in (["unexpected"], ["repeated", "repeated"], [True], [1]):
                with self.subTest(features=features):
                    artifact = fixture.events()[0]
                    artifact["features"] = features
                    with self.assertRaises(RuntimeError):
                        observation.validate_cli_artifact_configuration(artifact, ())

    def test_current_cli_metadata_feature_map_is_required_and_empty(self) -> None:
        for variation in ("missing", "boolean", "unauthorized"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                fixture.admission()
                path = Path(_text(_object(fixture.request["metadata"], "metadata")["path"], "metadata path"))
                metadata = observation.parse_json(path.read_bytes())
                package = _object(_array(metadata["packages"], "packages")[0], "package")
                if variation == "missing":
                    package.pop("features")
                else:
                    package["features"] = True if variation == "boolean" else {"unauthorized": []}
                fixture.write_json(path, metadata)
                fixture.request["metadata"] = observation.file_record(path)
                probe_path = Path(_text(_object(fixture.request["metadataObservation"], "probe")["path"], "probe path"))
                probe = observation.parse_json(probe_path.read_bytes())
                probe["stdout"] = fixture.request["metadata"]
                fixture.write_json(probe_path, probe)
                fixture.request["metadataObservation"] = observation.file_record(probe_path)
                fixture.save_request()
                with self.assertRaises(RuntimeError):
                    fixture.admission()
                self.assertFalse((fixture.attempt / "child.json").exists())
