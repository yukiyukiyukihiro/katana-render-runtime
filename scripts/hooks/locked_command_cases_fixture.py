from __future__ import annotations
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from run_locked_command import (
    run_locked_command,
)


class LockedCommandFixtureBase(unittest.TestCase):
    def _fake_rtk(self, root: Path, marker: Path) -> Path:
        executable = root / "bin/rtk"
        executable.parent.mkdir(parents=True)
        executable.write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            "from pathlib import Path\n"
            "if sys.argv[1:3] != ['proxy', 'cargo'] or sys.argv[3] != 'clean':\n"
            "    raise SystemExit(99)\n"
            f"Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        return executable

    def _run_protected_clean(self, root: Path, rtk: Path, producer_lock: Path) -> int:
        return run_locked_command(
            ["--protect-root-producer", "--", str(rtk), "proxy", "cargo", "clean"],
            root / "outer/review.lock",
            producer_lock,
            root,
        )

    def _fake_performance_coverage_just(self, root: Path, marker: Path) -> Path:
        executable = root / "bin/just"
        executable.parent.mkdir(parents=True, exist_ok=True)
        hooks = str(Path(__file__).parent)
        producer_lock = root / "producer/root-nextest-producer.lock"
        executable.write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            "from pathlib import Path\n"
            "if sys.argv[1:] != ['performance-harness-coverage-run']:\n"
            "    raise SystemExit(99)\n"
            f"sys.path.insert(0, {hooks!r})\n"
            "from local_review_lock import review_lock\n"
            "from local_review_state import ReviewError\n"
            "try:\n"
            f"    with review_lock(Path({str(producer_lock)!r})):\n"
            "        pass\n"
            "except ReviewError:\n"
            "    pass\n"
            "else:\n"
            "    raise SystemExit(98)\n"
            f"Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        return executable

    def _performance_coverage_fixture(
        self, root: Path
    ) -> tuple[Path, Path, Path, Path]:
        terminal_lock = root / ".moon/cache/krr-terminal-report.lock"
        producer_lock = root / "producer/root-nextest-producer.lock"
        marker = root / "child-ran"
        just = self._fake_performance_coverage_just(root, marker)
        terminal_lock.parent.mkdir(parents=True)
        producer_lock.parent.mkdir(parents=True)
        return terminal_lock, producer_lock, marker, just

    def _run_clean_with_refs(
        self,
        root: Path,
        launcher: list[str],
        options: list[str],
        producer_lock: Path,
        protected_refs: list[Path],
        path: str | None = None,
    ) -> int:
        environment = {"CARGO_TARGET_DIR": str(root / "target")}
        if protected_refs:
            environment["CARGO_CAPACITY_PROTECTED_REFS"] = json.dumps(
                [str(reference) for reference in protected_refs]
            )
        if path is not None:
            environment["PATH"] = path
        with patch.dict(os.environ, environment):
            return run_locked_command(
                [
                    "--protect-root-producer",
                    "--",
                    *launcher,
                    "cargo",
                    "clean",
                    *options,
                ],
                root / "outer/review.lock",
                producer_lock,
                root,
            )

    def _planned_package_clean(self, root: Path, plan: list[Path], *, exit_code: int = 0,
                               options: list[str] | None = None) -> tuple[int, list[list[str]]]:
        observed: list[list[str]] = []
        def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            observed.append(command)
            if "--dry-run" in command:
                return subprocess.CompletedProcess(command, exit_code,
                                                   "".join(f"{path}\n" for path in plan), "")
            return subprocess.CompletedProcess(command, 0, "", "")
        selected = options if options is not None else [
            "--profile", "dev", "-p", "katana-render-runtime", "-p", "katana-render-runtime-assets",
        ]
        with patch.object(subprocess, "run", side_effect=run):
            status = self._run_clean_with_refs(root, ["rtk", "proxy"], selected, root / "producer/lock",
                                               [root / "target/debug/krr"])
        return status, observed
