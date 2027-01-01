from __future__ import annotations
from pathlib import Path
import unittest
from cargo_capacity_guard import JsonObject
from cargo_capacity_guard_active_profile_fixtures import (
    cargo_env, real_cargo,
)
from capacity_active_profile_cases_support import protected_host_metadata


class SelectedCacheNativeFixture(unittest.TestCase):
    def prepared(self, root: Path) -> tuple[Path, list[Path], JsonObject]:
        host = root / "crates/kdr-linter"
        (host / "src").mkdir(parents=True)
        (root / "Cargo.toml").write_text('[workspace]\nmembers=["crates/kdr-linter"]\nresolver="2"\n')
        (host / "Cargo.toml").write_text('[package]\nname="kdr-linter"\nversion="0.1.0"\nedition="2021"\n'
                                        '[[bin]]\nname="mathjax_consumer_facts"\npath="src/main.rs"\n')
        (host / "src/lib.rs").write_text('pub fn value() -> u32 { 7 }\n')
        (host / "src/main.rs").write_text('fn main() { println!("{}", kdr_linter::value()); }\n')
        target = root / "target"
        real_cargo(root, ["build", "--offline", "--message-format=json"], cargo_env(target))
        refs, metadata = protected_host_metadata(root, target)
        return target, refs, metadata
