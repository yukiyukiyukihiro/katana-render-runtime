from __future__ import annotations

from argparse import Namespace
import hashlib
import json
import os
import time
from pathlib import Path
from dataclasses import dataclass
from moon_probe_inputs import (
    ASSESSMENT,
    DIRECT_INPUT_EVIDENCE,
    FIXTURE_SOURCE,
    MOON_TASK_CONTEXT_VARIABLES,
    initialize_isolated_git,
)


@dataclass(frozen=True)
class MoonFixture:
    bun: Path
    run_dir: Path
    direct_run_dir: Path
    fixture_root: Path
    probe: Path
    events_path: Path
    config_path: Path
    lock_path: Path
    moon_command: list[str]
    originals: dict[Path, bytes]
    source_bytes: dict[Path, bytes]
    source_pins: dict[str, str]
    results: list[dict[str, object]]
    config: dict[str, object]
    environment: dict[str, str]
    inputs: list[str]
    common_env: dict[str, str]


def prepare_fixture(args: Namespace) -> MoonFixture:
    moon_command: list[str] = args.moon
    bun = args.bun.resolve()
    assert bun.is_file(), "Bun executable is required"
    run_dir = ASSESSMENT / f"moon-contract-{time.time_ns()}"
    run_dir.mkdir(parents=True)
    direct_run_dir = DIRECT_INPUT_EVIDENCE / f"run-{time.time_ns()}"
    direct_run_dir.mkdir(parents=True)
    fixture_root = run_dir / "fixture"
    fixture_root.mkdir()
    fixture_sources = sorted(FIXTURE_SOURCE.glob("*.ts"))
    tracked_fixture_sources = [FIXTURE_SOURCE / ".gitignore", *fixture_sources]
    source_bytes = {path: path.read_bytes() for path in tracked_fixture_sources}
    source_pins = {
        str(path): hashlib.sha256(content).hexdigest()
        for path, content in source_bytes.items()
    }
    for source in tracked_fixture_sources:
        (fixture_root / source.name).write_bytes(source_bytes[source])
    originals = {
        fixture_root / source.name: source_bytes[source] for source in fixture_sources
    }
    initialize_isolated_git(fixture_root)
    probe = fixture_root / ".probe"
    probe.mkdir(exist_ok=True)
    (fixture_root / ".moon").mkdir(exist_ok=True)
    events_path = probe / "events.jsonl"
    events_path.write_text("")
    results: list[dict[str, object]] = []
    config_path, lock_path = probe / "config.json", probe / "lock.json"
    config: dict[str, object] = {"revision": "baseline", "staticFailure": False}
    config_path.write_text(json.dumps(config))
    lock_path.write_text(json.dumps({"revision": "baseline"}))
    workspace = {
        "projects": {"fixture": "."},
        "vcs": {"client": "git", "defaultBranch": "master", "sync": False},
    }
    (fixture_root / ".moon/workspace.yml").write_text(json.dumps(workspace))
    environment = os.environ.copy()
    # 入れ子のMoonには外側taskのworkspace/project情報を引き継がない。
    for variable in MOON_TASK_CONTEXT_VARIABLES:
        environment.pop(variable, None)
    environment.pop("MOON_CACHE_CAS_VERIFY_INTEGRITY", None)
    environment.pop("MOON_EXPERIMENT_CAS_OUTPUTS_CACHE", None)
    environment.update(
        {
            "MOON_TELEMETRY": "false",
            "MOON_CACHE": "read-write",
            "CACHE_CONTRACT_ENV": "baseline",
            "MOON_AUTO_INSTALL": "false",
            "PWD": str(fixture_root),
        }
    )
    inputs = [
        "moon-cache-subject.ts",
        "moon-cache-subject.test.ts",
        "moon-cache-task.ts",
        ".probe/config.json",
        ".probe/lock.json",
        "$CACHE_CONTRACT_ENV",
    ]
    common_env = {"CONTRACT_ROOT": str(fixture_root)}
    return MoonFixture(
        bun=bun,
        run_dir=run_dir,
        direct_run_dir=direct_run_dir,
        fixture_root=fixture_root,
        probe=probe,
        events_path=events_path,
        config_path=config_path,
        lock_path=lock_path,
        moon_command=moon_command,
        originals=originals,
        source_bytes=source_bytes,
        source_pins=source_pins,
        results=results,
        config=config,
        environment=environment,
        inputs=inputs,
        common_env=common_env,
    )
