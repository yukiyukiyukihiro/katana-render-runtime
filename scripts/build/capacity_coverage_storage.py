from __future__ import annotations
import capacity_swiftpm
import cargo_capacity_guard_lock

import subprocess
import stat
import sys
from pathlib import Path

from capacity_swiftpm import _stat_identity, _verify_swiftpm_aliases


def _coverage_stamp(path: Path, regular: bool = False) -> tuple[int, int, int, int, int, int]:
    cursor = Path(path.anchor)
    for part in path.parts[1:]:
        cursor /= part
        if stat.S_ISLNK(cursor.lstat().st_mode):
            raise RuntimeError("coverage protection path contains a symlink")
    value = path.lstat()
    if not stat.S_ISREG(value.st_mode) and (regular or not stat.S_ISDIR(value.st_mode)):
        raise RuntimeError("coverage protection path has an unknown kind")
    return value.st_dev, value.st_ino, value.st_mode, value.st_size, value.st_mtime_ns, value.st_ctime_ns


def _coverage_visit_stamp(path: Path, target: Path,
                          aliases: dict[Path, tuple[int, ...]]) -> tuple[int, int, int, int, int, int]:
    value = path.lstat()
    if not stat.S_ISLNK(value.st_mode):
        return _coverage_stamp(path)
    alias = capacity_swiftpm._swiftpm_release_alias_stat(path, target)
    if alias is None:
        raise RuntimeError("coverage protection path contains a symlink")
    aliases[path] = _stat_identity(alias)
    return alias.st_dev, alias.st_ino, alias.st_mode, alias.st_size, alias.st_mtime_ns, alias.st_ctime_ns


def coverage_cleanup_preflight(root: Path, target: Path, selected: Path,
                               protected_refs: list[str]) -> None:
    # workspace cleanとrunの暗黙cleanからmetadata targetの共有出力を保護する。
    footprint = (selected, target / "llvm-cov/html", target / "llvm-cov/text", target / "ui",
                 target / "tests/trybuild", target / "tests/target")
    _coverage_cleanup_preflight(root, target, footprint, protected_refs)


def _coverage_cleanup_preflight(root: Path, target: Path, footprint: tuple[Path, ...],
                                protected_refs: list[str]) -> None:
    references = {Path(name): _coverage_stamp(Path(name), regular=True) for name in protected_refs}
    protected = {value[:2] for value in references.values()}
    aliases: dict[Path, tuple[int, ...]] = {}
    for reference in references:
        if any(reference == path or path in reference.parents for path in footprint):
            raise RuntimeError("coverage cleanup intersects a protected consumer path")
    def visit(path: Path) -> None:
        try:
            value = _coverage_visit_stamp(path, target, aliases)
        except FileNotFoundError:
            return
        if value[0] != target.lstat().st_dev:
            raise RuntimeError("coverage cleanup crosses a device boundary")
        if value[:2] in protected:
            raise RuntimeError("coverage cleanup intersects a protected consumer inode")
        if stat.S_ISDIR(value[2]):
            for child in path.iterdir():
                visit(child)
    busy = cargo_capacity_guard_lock.busy_processes(target, root)
    if busy:
        raise RuntimeError(
            "coverage cleanup target is in use or inspection is unavailable: "
            + "; ".join(busy)
        )
    try:
        with cargo_capacity_guard_lock.ProfileLocks(target) as epoch:
            busy = cargo_capacity_guard_lock.busy_processes(target, root)
            if busy:
                raise RuntimeError("coverage cleanup target became busy: " + "; ".join(busy))
            for path in footprint:
                visit(path)
            _verify_swiftpm_aliases(aliases, target)
            for reference, value in references.items():
                if _coverage_stamp(reference, regular=True) != value:
                    raise RuntimeError("coverage protected consumer changed during inspection")
            epoch.verify()
    except BlockingIOError as error:
        raise RuntimeError("coverage cleanup Cargo lock is busy") from error
    # Cargoが同lockを取得するのでProfileLocksは子の起動前に解放し、外側GuardLockは維持する。
    _verify_swiftpm_aliases(aliases, target)
    for reference, value in references.items():
        if _coverage_stamp(reference, regular=True) != value:
            raise RuntimeError("coverage protected consumer changed before execution")


def _retire_root_coverage_siblings(
    root: Path, target: Path, cargo: list[str], protected_refs: list[str],
    retained_profiles: tuple[Path, ...], threshold: int,
) -> list[str]:
    # rootの計測profileとレポート・receiptは保持する。閉じたprofileの回収はCargoに委譲する。
    domains = (
        ("llvm-cov-performance-baseline", "krr-coverage", "scripts/html/performance-harness/Cargo.toml"),
        ("llvm-cov-performance-candidate", "krr-coverage", "scripts/html/performance-harness/Cargo.toml"),
        ("", "dev", "Cargo.toml"),
    )
    protected_paths = tuple(Path(name) for name in protected_refs)
    removed: list[str] = []
    for directory, profile, manifest in domains:
        used = capacity_swiftpm.size_bytes(target)
        if used is None:
            raise RuntimeError("cannot measure aggregate coverage size before profile cleanup")
        if used <= threshold:
            break
        parent = target / directory
        selected = parent / ("debug" if profile == "dev" else profile)
        if not selected.exists() and not selected.is_symlink():
            continue
        if any(selected == retained or selected in retained.parents or retained in selected.parents
               for retained in retained_profiles):
            continue
        if any(reference == selected or reference.is_relative_to(selected) for reference in protected_paths):
            continue
        _coverage_cleanup_preflight(root, target, (selected,), protected_refs)
        args = [*cargo, "clean", "--target-dir", str(parent), "--profile", profile,
                "--manifest-path", str(root / manifest), "--locked"]
        plan = subprocess.run([*args, "--dry-run", "--verbose"], cwd=root, check=False,
                              capture_output=True, text=True)
        lines = plan.stdout.splitlines()
        paths = [Path(line) for line in lines]
        if (plan.returncode or not paths or paths[-1] != selected or len(set(paths)) != len(paths)
                or any(str(path) != line or not path.is_relative_to(selected) or ".." in path.parts
                       for path, line in zip(paths, lines, strict=True))):
            raise RuntimeError("closed coverage profile clean plan differs from its fixed directory")
        _coverage_cleanup_preflight(root, target, (selected,), protected_refs)
        if (subprocess.run(args, cwd=root, check=False, stdout=sys.stderr).returncode
                or selected.exists() or selected.is_symlink()):
            raise RuntimeError("closed coverage profile cleanup failed")
        removed.append(str(selected.relative_to(target)))
    return removed
