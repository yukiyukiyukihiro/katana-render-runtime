from __future__ import annotations
import capacity_incremental

import hashlib
import os
import stat
from pathlib import Path
from collections.abc import Callable, Mapping

from capacity_policy import JsonObject
from capacity_values import _array, _object, _text


def _selected_input_check(root: Path, metadata: JsonObject, *, include_target_inputs: bool = False) -> Callable[[], None]:
    environment = os.environ.copy()
    configurations = capacity_incremental.cargo_configuration_paths(root, environment)
    members = {_text(item, "workspace member")
               for item in _array(metadata["workspace_members"], "workspace members")}
    manifests = [root / "Cargo.toml", root / "Cargo.lock"]
    for item in _array(metadata["packages"], "cargo packages"):
        package = _object(item, "cargo package")
        if package.get("id") in members:
            manifest = Path(_text(package["manifest_path"], "workspace manifest"))
            if not manifest.is_absolute() or manifest.resolve() != manifest or not manifest.is_relative_to(root):
                raise RuntimeError("workspace manifest is not canonical and contained")
            manifests.append(manifest)
    # glob workspace と config の追加も入力変更として検出し、metadata 後の依存追加を見逃さない。
    directories = ({parent for path in manifests for parent in (path.parent, *path.parents)
                    if parent.is_relative_to(root)} if not include_target_inputs else set())
    source_roots: set[Path] = set()
    optional_paths: set[Path] = set()
    for item in _array(metadata["packages"], "cargo packages"):
        package = _object(item, "cargo package")
        if package.get("id") not in members:
            continue
        package_root = Path(_text(package["manifest_path"], "workspace manifest")).parent
        if include_target_inputs:
            source_roots.update(package_root / name for name in ("src", "examples", "tests", "benches"))
        build_script = package_root / "build.rs"
        if include_target_inputs:
            optional_paths.add(build_script)
        if include_target_inputs:
            for target_item in _array(package.get("targets"), "Cargo target inputs"):
                target = _object(target_item, "Cargo target input")
                source = Path(_text(target.get("src_path"), "Cargo target source path"))
                if (not source.is_absolute() or source.resolve() != source
                        or not source.is_relative_to(package_root)):
                    raise RuntimeError("Cargo target source path is not canonical and package-contained")
                manifests.append(source)
    source_files: list[Path] = []
    for source_root in source_roots:
        if source_root.is_relative_to(root):
            directories.add(source_root)
            if source_root.exists():
                if source_root.is_symlink():
                    raise RuntimeError("selected target source tree contains a symlink")
                for directory, child_directories, file_names in os.walk(source_root, followlinks=False):
                    current = Path(directory)
                    directories.add(current)
                    if any((current / child).is_symlink() for child in child_directories):
                        raise RuntimeError("selected target source tree contains a symlink")
                    source_files.extend(current / name for name in file_names)
    config_bases = set() if include_target_inputs else {
        directory / ".cargo" for directory in (root, *root.parents)
    }
    if not include_target_inputs:
        config_bases.add(Path(environment.get("CARGO_HOME", str(Path.home() / ".cargo"))))
    paths = sorted(set(manifests + configurations + source_files))

    def stamp(value: os.stat_result) -> tuple[int, ...]:
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                value.st_size, value.st_mtime_ns, value.st_ctime_ns)

    def snapshot() -> tuple[list[tuple[Path, tuple[int, ...], str]],
                            dict[Path, list[str] | None], dict[Path, list[str] | None]]:
        files = []
        for path in paths:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                before = os.fstat(descriptor)
                if not stat.S_ISREG(before.st_mode):
                    raise RuntimeError("selected metadata input is not a regular file")
                with os.fdopen(os.dup(descriptor), "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()
                after = os.fstat(descriptor)
                if stamp(before) != stamp(after) or stamp(path.lstat()) != stamp(after):
                    raise RuntimeError("selected metadata input changed while reading")
                files.append((path, stamp(after), digest))
            finally:
                os.close(descriptor)
        for path in sorted(optional_paths):
            try:
                descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            except FileNotFoundError:
                files.append((path, (-1,), ""))
                continue
            try:
                before = os.fstat(descriptor)
                if not stat.S_ISREG(before.st_mode):
                    raise RuntimeError("optional Cargo build script is not a regular file")
                with os.fdopen(os.dup(descriptor), "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()
                after = os.fstat(descriptor)
                if stamp(before) != stamp(after) or stamp(path.lstat()) != stamp(after):
                    raise RuntimeError("optional Cargo build script changed while reading")
                files.append((path, stamp(after), digest))
            finally:
                os.close(descriptor)
        return (files, {path: sorted(os.listdir(path)) if path.is_dir() else None for path in directories},
                {path: sorted(os.listdir(path)) if path.exists() else None for path in config_bases})

    initial = snapshot()

    def verify() -> None:
        current_environment = os.environ.copy()
        current_configurations = capacity_incremental.cargo_configuration_paths(root, environment)
        current = snapshot()
        environment_keys = sorted(
            key for key in environment.keys() | current_environment.keys()
            if environment.get(key) != current_environment.get(key)
        )
        if (environment_keys or current_configurations != configurations or current != initial):
            try:
                diagnostic_configurations = capacity_incremental.cargo_configuration_paths(root, current_environment)
            except (OSError, RuntimeError):
                diagnostic_configurations = configurations
            initial_files, initial_directories, initial_config_entries = initial
            current_files, current_directories, current_config_entries = current
            initial_file_map = {path: (file_stamp, digest) for path, file_stamp, digest in initial_files}
            current_file_map = {path: (file_stamp, digest) for path, file_stamp, digest in current_files}

            def bounded(items: set[str]) -> list[str]:
                ordered = sorted(items)
                result = [item if len(item) <= 128 else f"{item[:64]}...{item[-64:]}"
                          for item in ordered[:3]]
                if len(ordered) > len(result):
                    result.append(f"... (+{len(ordered) - len(result)} more)")
                return result

            diagnostics = [f"environment_keys_changed={bounded(set(environment_keys))}"]
            added_configs = {str(path) for path in diagnostic_configurations} - {str(path) for path in configurations}
            removed_configs = {str(path) for path in configurations} - {str(path) for path in diagnostic_configurations}
            if added_configs or removed_configs:
                diagnostics.append(
                    f"config_paths_added={bounded(added_configs)} config_paths_removed={bounded(removed_configs)}"
                )
            changed_files = {
                str(path) for path in initial_file_map.keys() | current_file_map.keys()
                if initial_file_map.get(path) != current_file_map.get(path)
            }
            if changed_files:
                diagnostics.append(f"input_files_changed={bounded(changed_files)}")

            def entry_deltas(
                before: Mapping[Path, list[str] | None],
                after: Mapping[Path, list[str] | None],
            ) -> tuple[set[str], set[str]]:
                added: set[str] = set()
                removed: set[str] = set()
                for directory in before.keys() | after.keys():
                    before_names = set(before.get(directory) or [])
                    after_names = set(after.get(directory) or [])
                    added.update(f"{directory / name}" for name in after_names - before_names)
                    removed.update(f"{directory / name}" for name in before_names - after_names)
                return added, removed

            added_entries, removed_entries = entry_deltas(initial_directories, current_directories)
            if added_entries or removed_entries:
                diagnostics.append(
                    f"directory_entries_added={bounded(added_entries)} directory_entries_removed={bounded(removed_entries)}"
                )
            added_entries, removed_entries = entry_deltas(initial_config_entries, current_config_entries)
            if added_entries or removed_entries:
                diagnostics.append(
                    f"config_entries_added={bounded(added_entries)} config_entries_removed={bounded(removed_entries)}"
                )
            changed_config_bases = {
                str(path) for path in initial_config_entries.keys() | current_config_entries.keys()
                if (initial_config_entries.get(path) is None) != (current_config_entries.get(path) is None)
            }
            if changed_config_bases:
                diagnostics.append(f"config_base_presence_changed={bounded(changed_config_bases)}")
            message = "selected metadata inputs changed; artifacts retained"
            detail = "; ".join(diagnostics)
            raise RuntimeError(f"{message}; diagnostics: {detail[:4096]}")

    return verify
