from __future__ import annotations
from pathlib import Path
import unittest
from cargo_capacity_guard import JsonObject
from cargo_capacity_guard_active_profile_fixtures import (
    cargo_env, real_cargo,
)
from capacity_active_profile_cases_support import protected_host_metadata


class OwnedBuildScriptNativeFixture(unittest.TestCase):
    def workspace(self, root: Path) -> None:
        (root / "Cargo.toml").write_text('[workspace]\nmembers=["crates/kdr-linter","crates/worker"]\nresolver="2"\n')
        host = root / "crates/kdr-linter"
        worker = root / "crates/worker"
        for package in (host, worker):
            (package / "src").mkdir(parents=True)
        (host / "Cargo.toml").write_text('[package]\nname="kdr-linter"\nversion="0.1.0"\nedition="2021"\n'
                                         '[[bin]]\nname="mathjax_consumer_facts"\npath="src/main.rs"\n')
        (host / "src/main.rs").write_text('fn main() { println!("selected host"); }\n')
        (worker / "Cargo.toml").write_text('[package]\nname="worker"\nversion="0.1.0"\nedition="2021"\n'
                                           '[features]\nalternate=[]\n'
                                           '[[bin]]\nname="worker_probe"\npath="src/main.rs"\n')
        (worker / "src/lib.rs").write_text('include!(concat!(env!("OUT_DIR"), "/generated.rs"));\n')
        (worker / "src/main.rs").write_text('fn main() { println!("{}", worker::value()); }\n')
        (worker / "build.rs").write_text(
            'fn main() {\n'
            ' let out = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());\n'
            ' std::fs::write(out.join("generated.rs"), "pub fn value() -> u32 { 7 }\\n").unwrap();\n'
            ' println!("cargo:rerun-if-changed=build.rs");\n'
            '}\n',
        )

    def prepared(self, root: Path) -> tuple[Path, Path, list[Path], JsonObject]:
        self.workspace(root)
        target = root / "target"
        env = cargo_env(target)
        real_cargo(root, ["build", "--offline", "--message-format=json"], env)
        old = list((target / "debug/build").glob("worker-*/build-script-build"))
        self.assertEqual(len(old), 1)
        real_cargo(root, ["build", "--offline", "--features", "worker/alternate", "--message-format=json"], env)
        (root / "old-fingerprint").mkdir()
        fingerprint = target / "debug/.fingerprint" / old[0].parent.name
        fingerprint.rename(root / "old-fingerprint" / fingerprint.name)
        refs, metadata = protected_host_metadata(root, target)
        return target, old[0].parent, refs, metadata
