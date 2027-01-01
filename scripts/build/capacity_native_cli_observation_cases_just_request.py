from __future__ import annotations
import hashlib
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as observation
from cargo_capacity_guard import _object, _text
from capacity_native_cli_observation_cases_support import Fixture


class JustRequestCases(unittest.TestCase):
    def test_request_ttl_pair_unknown_environment_and_wrapper_rejections(self) -> None:
        for variation in ("expired", "future", "missing-sha", "missing-path", "wrapper", "extra-flag",
                          "rustc", "launcher-resolution", "config"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                if variation in ("expired", "future"):
                    issued = time.monotonic_ns() + (1_000_000_000 if variation == "future" else -121_000_000_000)
                    fixture.request["issuedMonotonicNs"] = str(issued)
                    fixture.request["expiresMonotonicNs"] = str(issued + observation.REQUEST_TTL_NS)
                    fixture.save_request()
                elif variation == "missing-sha":
                    fixture.full_environment.pop(observation.REQUEST_SHA_ENV)
                elif variation == "missing-path":
                    fixture.full_environment.pop(observation.REQUEST_ENV)
                elif variation == "wrapper":
                    fixture.command = [str(Path(shutil.which("rtk") or "").resolve()), "proxy", *fixture.command]
                elif variation == "extra-flag":
                    fixture.command.append("--release")
                elif variation == "rustc":
                    fixture.full_environment["RUSTC_WRAPPER"] = "/arbitrary"
                elif variation == "launcher-resolution":
                    launcher = _object(fixture.request["cargoLauncher"], "Cargo launcher").copy()
                    launcher["resolutionArgv"] = [
                        _text(launcher["resolvedPath"], "Rustup path"), "which", "rustc"]
                    fixture.request["cargoLauncher"] = launcher
                    fixture.save_request()
                else:
                    config = fixture.home / ".cargo/config.toml"
                    config.parent.mkdir(parents=True)
                    config.write_text('[build]\nrustc-wrapper = "arbitrary"\n')
                with self.assertRaises((RuntimeError, OSError)):
                    fixture.admission()
                self.assertFalse((fixture.attempt / "child.json").exists())

    def test_current_registry_role_order_and_protected_hardlink_aliases_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            alias = fixture.root / "tmp/aaa-protected-alias.bin"
            os.link(fixture.protected, alias)
            row = {**fixture.protected_row, "path": str(alias)}
            refs = [fixture.protected_row, row]
            fixture.write_json(fixture.registry, {"schema": "krr-protected-refs-successor-v1",
                                                  "physicalRefCount": 2, "refs": refs})
            cap = _object(fixture.request["capacityAdmission"], "capacity")
            cap["refs"] = refs
            cap["protectedRegistry"] = observation.file_record(fixture.registry)
            value = json.dumps([str(fixture.protected), str(alias)])
            fixture.environment["CARGO_CAPACITY_PROTECTED_REFS"] = value
            cap["environmentValue"] = value
            cap["environmentSha256"] = hashlib.sha256(value.encode()).hexdigest()
            fixture.save_environment_proof()
            admission = fixture.admission()
            self.assertEqual(admission.protected, [str(fixture.protected), str(alias)])
            self.assertEqual(alias.stat().st_ino, fixture.protected.stat().st_ino)

    def test_existing_just_exports_are_admitted_only_when_empty(self) -> None:
        for key in observation.EMPTY_JUST_ENVIRONMENT_KEYS:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                fixture.admission()
                fixture.full_environment[key] = "selected"
                with self.assertRaisesRegex(RuntimeError, "selectors must be empty"):
                    fixture.admission()
                self.assertFalse((fixture.attempt / "child.json").exists())

    def test_just_cargo_and_concurrency_exports_reject_drift(self) -> None:
        for key, value in (("CARGO", "cargo"), ("CARGO_BUILD_JOBS", "3"), ("TEST_THREADS", "0")):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                fixture.admission()
                fixture.environment[key] = value
                fixture.save_environment_proof()
                with self.assertRaisesRegex(RuntimeError, "Just (Cargo|concurrency) export"):
                    fixture.admission()
                self.assertFalse((fixture.attempt / "child.json").exists())

    def test_explicit_rustup_toolchain_remains_bound_to_request_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            fixture.environment["RUSTUP_TOOLCHAIN"] = "1.99.1"
            fixture.save_environment_proof()
            self.assertEqual(fixture.admission().environment["RUSTUP_TOOLCHAIN"], "1.99.1")
            fixture.full_environment["RUSTUP_TOOLCHAIN"] = "stable"
            with self.assertRaisesRegex(RuntimeError, "Cargo environment differs"):
                fixture.admission()
            self.assertFalse((fixture.attempt / "child.json").exists())

    def test_just_shell_overlay_values_remain_exactly_bound(self) -> None:
        for key, value in (("PWD", "/wrong"), ("SHLVL", "1"), ("_", "/arbitrary/python3"),
                           ("__CF_USER_TEXT_ENCODING", "0x0:0x0:0x0")):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                fixture.full_environment[key] = value
                with self.assertRaises(RuntimeError):
                    fixture.admission()
                self.assertFalse((fixture.attempt / "child.json").exists())

    def test_duplicate_json_utf8_size_bool_symlink_and_role_alias(self) -> None:
        for variation in ("duplicate", "utf8", "size-bool", "symlink", "alias", "stale-output"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory))
                if variation == "duplicate":
                    fixture.request_path.write_bytes(b'{"schema":"x","schema":"y"}')
                elif variation == "utf8":
                    fixture.request_path.write_bytes(b"\xff")
                elif variation == "size-bool":
                    _object(fixture.request["cargo"], "cargo")["size"] = True
                    fixture.save_request()
                elif variation == "symlink":
                    alias = fixture.attempt / "alias.json"
                    alias.symlink_to(fixture.request_path)
                    fixture.full_environment[observation.REQUEST_ENV] = str(alias)
                elif variation == "alias":
                    fixture.request["metadataObservation"] = fixture.request["metadata"]
                    fixture.save_request()
                else:
                    (fixture.attempt / "observation.json").write_text("stale")
                if variation in ("duplicate", "utf8"):
                    fixture.full_environment[observation.REQUEST_SHA_ENV] = hashlib.sha256(fixture.request_path.read_bytes()).hexdigest()
                with self.assertRaises((RuntimeError, OSError)):
                    fixture.admission()
