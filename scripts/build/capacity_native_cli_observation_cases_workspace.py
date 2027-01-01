from __future__ import annotations
import hashlib
from native_guard_inputs import GUARD_CODE
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as observation
from cargo_capacity_guard import JsonObject, _text


def fixture_rtk() -> Path:
    # WHY: シェルの起動設定ではなくRTK自身が子プロセスへ渡す環境を検証する。
    pinned = os.environ.get("KRR_CONTRACT_RTK_DIRECTORY")
    for directory in (pinned,) if pinned else os.get_exec_path():
        candidate = shutil.which("rtk", path=directory)
        if candidate is None:
            continue
        executable = Path(candidate).resolve(strict=True)
        with executable.open("rb") as stream:
            if stream.read(2) != b"#!":
                return executable
    raise AssertionError("native RTK fixture provenance unavailable")

class ObservationWorkspace:
    @staticmethod
    def write_json(path: Path, value: object) -> None:
        path.write_text(json.dumps(value))

    def save_request(self) -> None:
        self.write_json(self.request_path, self.request)
        self.full_environment = {**self.environment, observation.REQUEST_ENV: str(self.request_path),
                                 observation.REQUEST_SHA_ENV: hashlib.sha256(self.request_path.read_bytes()).hexdigest()}

    def __init__(self, directory: Path, action: str = "") -> None:
        directory = directory.resolve()
        self.root = directory / "repository"
        self.root.mkdir()
        self.tools = directory / "tools"
        self.tools.mkdir()
        self.home = directory / "home"
        self.home.mkdir()
        self.nonce = "a" * 64
        self.attempt = self.root / "tmp" / self.nonce
        self.attempt.mkdir(parents=True)
        self.target = self.root / "target"
        self.binary = self.target / "debug/krr"
        self.binary.parent.mkdir(parents=True)
        self.binary.write_bytes(b"before")
        self.request_path = self.attempt / "request.json"
        toolchain = directory / "toolchain"
        toolchain.mkdir()
        self.cargo = toolchain / "cargo"
        rustc = toolchain / "rustc"
        rustc.write_text("#!/usr/bin/false\n")
        rustc.chmod(0o700)
        child = (
            "import json,os,pathlib,signal,subprocess,sys,time\n"
            f"root=pathlib.Path({str(self.root)!r}); attempt=pathlib.Path({str(self.attempt)!r})\n"
            "(attempt/'child.json').write_text(json.dumps({'argv':sys.argv,'environment':dict(os.environ),"
            "'pid':os.getpid(),'parent':os.getppid(),'sid':os.getsid(0),'pgid':os.getpgrp()}))\n"
            + action + "\n"
            "binary=root/'target/debug/krr'; binary.write_bytes(b'after')\n"
            "event={'reason':'compiler-artifact','package_id':'cli-id','target':{'name':'krr','kind':['bin'],"
            "'src_path':str(root/'crates/katana-render-runtime-cli/src/main.rs')},"
            "'executable':str(binary),'filenames':[str(binary)],'fresh':False,'features':[],"
            "'profile':{'opt_level':'0','debuginfo':2,'debug_assertions':True,'overflow_checks':True,'test':False}}\n"
            "print(json.dumps(event),flush=True); print(json.dumps({'reason':'build-finished','success':True}),flush=True)\n"
        )
        self.cargo.write_text("#!" + str(Path(sys.executable).resolve()) + "\n" + child)
        self.cargo.chmod(0o700)
        rustup = self.tools / "rustup"
        rustup.write_text(
            "#!" + str(Path(sys.executable).resolve()) + "\n"
            "import os,sys\n"
            f"tools = {{'cargo': {str(self.cargo)!r}, 'rustc': {str(rustc)!r}}}\n"
            "if sys.argv[1] == 'which':\n"
            "    sys.stdout.write(tools[sys.argv[2]] + '\\n')\n"
            "else:\n"
            "    cargo = tools['cargo']\n"
            "    os.execv(cargo, [cargo, *sys.argv[1:]])\n"
        )
        rustup.chmod(0o700)
        cargo_launcher = self.tools / "cargo"
        rustc_launcher = self.tools / "rustc"
        cargo_launcher.symlink_to(rustup)
        rustc_launcher.symlink_to(rustup)
        self.rtk = fixture_rtk()
        proxy = self.tools / "rtk"
        proxy.symlink_to(self.rtk)
        self.command = [str(proxy), "proxy", "cargo", *observation.BUILD_FLAGS]
        self.protected = self.root / "tmp/protected.bin"
        self.protected.write_bytes(b"protected")
        self.environment = {
            "PATH": os.pathsep.join((str(self.tools), os.defpath)),
            "HOME": str(self.home),
            "RUSTFLAGS": "-D warnings",
            "LC_CTYPE": "C.UTF-8" if sys.platform.startswith("linux") else "UTF-8",
            "CARGO_TARGET_DIR": str(self.target),
            "CARGO_CAPACITY_PROTECTED_REFS": json.dumps([str(self.protected)]),
        }
        self.environment.update({"CARGO": " ".join(observation.cargo_proxy_command(self.environment)),
                                 "CARGO_BUILD_JOBS": observation.JUST_DEFAULT_CONCURRENCY,
                                 "TEST_THREADS": observation.JUST_DEFAULT_CONCURRENCY})
        self.environment.update({key: "" for key in observation.EMPTY_JUST_ENVIRONMENT_KEYS})
        self.environment.update(PWD=str(self.root), SHLVL="0", _=shutil.which("python3", path=self.environment["PATH"]) or "")
        if sys.platform == "darwin":
            self.environment["__CF_USER_TEXT_ENCODING"] = os.environ.get("__CF_USER_TEXT_ENCODING", f"0x{os.getuid():X}:0x0:0x0")
        self.root.joinpath(".gitignore").write_text("tmp/\ntarget/\n")
        source_paths = ("Cargo.toml", "Cargo.lock", "Justfile", "crates/katana-render-runtime-cli/Cargo.toml",
                        "crates/katana-render-runtime-cli/src/main.rs")
        for name in source_paths:
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(name)
        self.root.joinpath("crates/katana-render-runtime-cli/Cargo.toml").write_text(
            '[package]\nname = "katana-render-runtime-cli"\nversion = "0.4.24"\n')
        managed = Path(__file__).parent
        for name in GUARD_CODE:
            destination = self.root / "scripts/build" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(managed / name, destination)
        subprocess.run(["git", "init", "--quiet", str(self.root)], check=True, capture_output=True)
        rows = sorted((observation.file_record(path) for path in self.root.rglob("*")
                       if path.is_file() and not path.is_relative_to(self.root / ".git")
                       and not path.is_relative_to(self.root / "tmp") and not path.is_relative_to(self.target)),
                      key=lambda row: _text(row["path"], "path").encode())
        self.source = self.attempt / "source.json"
        self.write_json(self.source, {"schema": "krr-native-build-source-manifest-v1",
                                     "files": rows, "digest": observation.source_digest(rows)})
        self.state = self.root / "tmp/.cargo-capacity-guard-v2.json"
        self.write_json(self.state, {key: value for key, value in observation.policy(self.target).items()
                                     if key != "threshold_bytes"})
        metadata = self.attempt / "metadata.json"
        self.write_json(metadata, {"version": 1, "workspace_root": str(self.root), "target_directory": str(self.target),
            "packages": [{"id": "cli-id", "name": "katana-render-runtime-cli", "features": {},
                          "manifest_path": str(self.root / "crates/katana-render-runtime-cli/Cargo.toml"),
                          "targets": [{"name": "krr", "kind": ["bin"],
                                       "src_path": str(self.root / "crates/katana-render-runtime-cli/src/main.rs")}]}]})
        stderr = self.attempt / "metadata.stderr.raw"
        stderr.write_bytes(b"")
        probe = self.attempt / "metadata-observation.json"
        self.write_json(probe, {"argv": [str(self.rtk), "proxy", str(cargo_launcher), "metadata", "--frozen",
                                       "--format-version", "1", "--no-deps", "--manifest-path", str(self.root / "Cargo.toml")],
            "stdout": observation.file_record(metadata), "stderr": observation.file_record(stderr),
            "label": "probe-1-cargo-metadata", "cwd": str(self.root), "attemptToken": self.nonce,
            "environment": self.environment, "environmentSha256": observation.environment_digest(self.environment),
            "pid": os.getpid(), "actualExit": 0, "startedNs": "1", "endedNs": "2", "reaped": True, "errors": []})
        pin = observation.file_record(self.protected)
        value = self.protected.stat()
        self.protected_row = {**pin, "dev": value.st_dev, "ino": value.st_ino, "mode": value.st_mode}
        self.registry = self.root / "tmp/registry.json"
        self.write_json(self.registry, {"schema": "krr-protected-refs-successor-v1", "physicalRefCount": 1,
                                       "refs": [self.protected_row]})
        issued = time.monotonic_ns()
        self.request: JsonObject = {
            "schema": observation.REQUEST_SCHEMA, "attemptToken": self.nonce, "cwd": str(self.root),
            "target": str(self.target), "binaryPath": str(self.binary),
            "issuedMonotonicNs": str(issued), "expiresMonotonicNs": str(issued + observation.REQUEST_TTL_NS),
            "cargo": observation.file_record(self.cargo), "rustc": observation.file_record(rustc),
            "cargoLauncher": {"path": str(cargo_launcher), "resolvedPath": str(rustup),
                              "sha256": observation.file_record(rustup)["sha256"],
                              "resolutionArgv": [str(rustup), "which", "cargo"]},
            "rustcLauncher": {"path": str(rustc_launcher), "resolvedPath": str(rustup),
                              "sha256": observation.file_record(rustup)["sha256"],
                              "resolutionArgv": [str(rustup), "which", "rustc"]},
            "sourceManifest": observation.file_record(self.source),
            "sourceDigest": observation.source_digest(rows), "metadata": observation.file_record(metadata),
            "metadataObservation": observation.file_record(probe),
            "expectedPackage": {"id": "cli-id", "name": "katana-render-runtime-cli",
                                "manifestPath": str(self.root / "crates/katana-render-runtime-cli/Cargo.toml")},
            "expectedTarget": {"name": "krr", "kind": ["bin"],
                               "srcPath": str(self.root / "crates/katana-render-runtime-cli/src/main.rs")},
            "environment": self.environment, "environmentSha256": observation.environment_digest(self.environment),
            "guardCodePins": [observation.file_record(self.root / "scripts/build" / name) for name in GUARD_CODE],
            "capacityAdmission": {"state": observation.file_record(self.state),
                "protectedRegistry": observation.file_record(self.registry), "refs": [self.protected_row],
                "capacityPolicy": observation.policy(self.target),
                "environmentValue": self.environment["CARGO_CAPACITY_PROTECTED_REFS"],
                "environmentSha256": hashlib.sha256(self.environment["CARGO_CAPACITY_PROTECTED_REFS"].encode()).hexdigest()},
        }
        self.save_request()
