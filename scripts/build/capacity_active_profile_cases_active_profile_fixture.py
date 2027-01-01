from __future__ import annotations
import json
import os
from pathlib import Path
import unittest
from cargo_capacity_guard_active_profile_fixtures import (
    active_files, cargo_env, cargo_messages, identities, real_cargo,
)


class ActiveProfileFixture(unittest.TestCase):
    def assert_warm_release(self, root: Path, active: list[Path], phase: str) -> list[str]:
        before = identities(active_files(active))
        scope = active[0].parent
        stdout = real_cargo(root, ["build", "--release", "--offline", "--message-format=json"],
                            cargo_env(scope, scope / "build"))
        rows = cargo_messages(stdout)
        artifacts = [row for row in rows if row.get("reason") == "compiler-artifact"]
        self.assertTrue(artifacts, "actual compiler-artifact JSON is required")
        self.assertTrue(all(row["fresh"] is True for row in artifacts), artifacts)
        after = identities(active_files(active))
        self.assertEqual([(r[0], r[1], r[3], r[4]) for r in before],
                         [(r[0], r[1], r[3], r[4]) for r in after])
        delta = [str(Path(old[0]).relative_to(root))
                 for index, old in enumerate(before) if old[2] != after[index][2]]
        destination = os.environ.get("CAPACITY_FIXTURE_LOG_DIR")
        if destination:
            path = Path(destination) / (root.name + "-" + phase + ".json")
            path.write_text(json.dumps({"before": before, "after": after, "inodeOnlyChanges": delta,
                                         "compilerArtifacts": artifacts}, sort_keys=True) + "\n")
        return delta

    def real_workspace_closure(self, inactive: Path) -> tuple[Path, list[Path]]:
        objects = sorted((inactive / "deps").glob("helper-*.rcgu.o"))
        if objects:
            artifact = objects[0]
        else:
            objects = sorted((inactive / "incremental").glob("helper-*/*/*.o"))
            self.assertTrue(objects, "actual helper Cargo object required")
            libraries = sorted((inactive / "deps").glob("libhelper-*.rlib"))
            self.assertEqual(len(libraries), 1, "actual helper Cargo artifact hash required")
            # Linuxでも実Cargoオブジェクトへの同一inodeのリンクを検査する。
            unit = libraries[0].stem.removeprefix("lib")
            artifact = inactive / "deps" / f"{unit}.{objects[0].stem}.rcgu.o"
            os.link(objects[0], artifact)
        linked = [p for p in (inactive / "incremental").rglob("*.o")
                  if p.stat().st_ino == artifact.stat().st_ino]
        self.assertTrue(linked, "real deps/incremental inode alias required")
        os.utime(artifact, ns=(1, 1))
        return artifact, linked
