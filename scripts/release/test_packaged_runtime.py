#!/usr/bin/env python3
"""公開前アセットを含むパッケージ済みランタイムをオフラインで検査する。"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from package_archive_members import (
    ASSET_CRATE as ASSET_CRATE, CommandRunner as CommandRunner,
    REGISTRY_SOURCE as REGISTRY_SOURCE, ROOT as ROOT, RUNTIME_CRATE as RUNTIME_CRATE,
    VendorManifest as VendorManifest, asset_archive_members as asset_archive_members,
    sha256_bytes as sha256_bytes, verify_asset_lock_entry as verify_asset_lock_entry,
)
from package_vendor_install import (
    _read_owned_vendor_manifest as _read_owned_vendor_manifest,
    packaged_test_command as packaged_test_command,
    parse_cargo_command as parse_cargo_command, stage_asset_archive as stage_asset_archive,
)
from package_archive_members import _crate_archive_members, _safe_relative_path


def _extract_public_fixtures(archive: Path, workspace: Path) -> None:
    fixture_count = 0
    with tarfile.open(archive, mode="r:") as source:
        for member in source:
            relative = PurePosixPath(member.name)
            _safe_relative_path(relative, member.name)
            if relative.parts == ("tests",) and member.isdir():
                continue
            if relative.parts[:2] != ("tests", "fixtures"):
                raise ValueError(f"packaged test fixture is outside tests/fixtures: {member.name}")
            if member.isdir():
                continue
            if not member.isfile() or len(relative.parts) < 3:
                raise ValueError(f"packaged test fixture is not a regular file: {member.name}")
            fixture = source.extractfile(member)
            if fixture is None:
                raise ValueError(f"could not read packaged test fixture: {member.name}")
            destination = workspace.joinpath(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with fixture, destination.open("xb") as output:
                shutil.copyfileobj(fixture, output)
            if member.mode & 0o111:
                destination.chmod(member.mode & 0o777)
            fixture_count += 1
    if fixture_count == 0:
        raise ValueError("packaged test fixture archive is empty")


def _run_in_packaged_workspace(
    workspace: Path, package_dir: Path, version: str, cargo: Sequence[str],
    test_threads: int, target: Path, runner: CommandRunner,
) -> int:
    package = workspace / "crates" / RUNTIME_CRATE
    runtime_archive = package_dir / f"{RUNTIME_CRATE}-{version}.crate"
    asset_archive = package_dir / f"{ASSET_CRATE}-{version}.crate"
    for name, content in _crate_archive_members(runtime_archive, RUNTIME_CRATE, version).items():
        file = package / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
    lock = package / "Cargo.lock"
    verify_asset_lock_entry(lock, asset_archive, version)
    lock_before = lock.read_bytes()
    vendor = package_dir / "packaged-test-vendor"
    vendor_command = [*cargo, "vendor", "--locked", "--versioned-dirs", str(vendor)]
    result = runner(vendor_command, cwd=ROOT, check=False)
    if result.returncode:
        return result.returncode
    stage_asset_archive(asset_archive, vendor / f"{ASSET_CRATE}-{version}", version)
    fixtures = workspace / "public-fixtures.tar"
    with fixtures.open("xb") as output:
        result = runner(["git", "archive", "--format=tar", "HEAD", "tests/fixtures"],
                        cwd=ROOT, stdout=output, check=False)
    if result.returncode:
        return result.returncode
    _extract_public_fixtures(fixtures, workspace)
    fixtures.unlink()
    status = runner(packaged_test_command(cargo, package / "Cargo.toml", vendor, test_threads, target),
                    cwd=ROOT, check=False).returncode
    if lock.read_bytes() != lock_before:
        print("packaged runtime Cargo.lock changed during test", file=sys.stderr)
        return status or 1
    return status


def run_packaged_test(
    version: str,
    cargo: Sequence[str],
    test_threads: int = 1,
    runner: CommandRunner = subprocess.run,
) -> int:
    version_pattern = (
        r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\."
        r"(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
    )
    if re.fullmatch(version_pattern, version) is None:
        raise ValueError(f"invalid bare crate version: {version}")
    package_dir = ROOT / "target" / "package"
    cached_target = package_dir / f"{RUNTIME_CRATE}-{version}" / "target"
    target = Path(os.environ.get("CARGO_TARGET_DIR", str(cached_target)))
    with tempfile.TemporaryDirectory(prefix="packaged-runtime-test-", dir=package_dir) as directory:
        return _run_in_packaged_workspace(Path(directory), package_dir, version, cargo,
                                          test_threads, target, runner)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="bare crate version, for example 0.4.23")
    parser.add_argument(
        "--cargo", default="cargo", help="configured cargo command, optionally with a wrapper"
    )
    parser.add_argument(
        "--test-threads", type=int, default=1, help="Rust test harness worker count"
    )
    args = parser.parse_args(argv)
    if args.test_threads < 1:
        parser.error("--test-threads must be at least 1")
    try:
        cargo = parse_cargo_command(args.cargo)
        return run_packaged_test(args.version, cargo, args.test_threads)
    except (OSError, tarfile.TarError, ValueError) as error:
        print(f"packaged runtime test setup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
