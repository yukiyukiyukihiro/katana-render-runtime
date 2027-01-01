from __future__ import annotations

import os
import subprocess
from pathlib import Path
from verify_push_issue import ContractViolation


def _git_head(repository: Path) -> str:
    result = subprocess.run(
        ["git", "--no-replace-objects", "rev-parse", "HEAD"],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _git_bytes(repository: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", *arguments],
        cwd=repository,
        check=True,
        capture_output=True,
    )
    return result.stdout


def _supports_worktree_executable_mode(repository: Path) -> bool:
    if os.name != "posix":
        return False
    try:
        configured = _git_bytes(repository, "config", "--bool", "--get", "core.filemode")
    except subprocess.CalledProcessError as error:
        if error.returncode != 1:
            raise
        return True
    return configured.strip() == b"true"


def _core_symlinks_disabled(repository: Path) -> bool:
    try:
        configured = _git_bytes(
            repository, "config", "--bool", "--get", "core.symlinks"
        )
    except subprocess.CalledProcessError as error:
        if error.returncode != 1:
            raise
        return False
    return configured.strip() == b"false"


def _checkout_configuration(repository: Path) -> dict[str, str]:
    arguments = [
        "git",
        "--no-replace-objects",
        "config",
        "--type=bool-or-str",
        "--null",
        "--get-regexp",
        r"^core\.(autocrlf|eol)$",
    ]
    result = subprocess.run(
        arguments,
        cwd=repository,
        capture_output=True,
        check=False,
    )
    if result.returncode == 1:
        return {}
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, arguments, output=result.stdout, stderr=result.stderr
        )
    configuration: dict[str, str] = {}
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        key, separator, value = record.partition(b"\n")
        if not separator:
            raise ContractViolation("Git checkout設定を確認できません")
        try:
            configuration[key.decode("ascii").lower()] = value.decode("ascii").lower()
        except UnicodeDecodeError as error:
            raise ContractViolation("Git checkout設定を確認できません") from error
    return configuration


def _cached_checkout_attributes(
    repository: Path, names: list[str]
) -> dict[str, dict[str, str]]:
    attributes = ("text", "eol", "filter", "working-tree-encoding")
    name_set = set(names)
    arguments = [
        "git",
        "--no-replace-objects",
        "check-attr",
        "--cached",
        "-z",
        "--stdin",
        *attributes,
    ]
    input_bytes = b"".join(os.fsencode(name) + b"\0" for name in names)
    result = subprocess.run(
        arguments,
        cwd=repository,
        check=True,
        capture_output=True,
        input=input_bytes,
    )
    fields = result.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    expected_fields = len(names) * len(attributes) * 3
    if len(fields) != expected_fields:
        raise ContractViolation("Git checkout属性を確認できません")
    values: dict[str, dict[str, str]] = {}
    for offset in range(0, len(fields), 3):
        name, attribute, value = fields[offset:offset + 3]
        try:
            decoded_name = os.fsdecode(name)
            decoded_attribute = attribute.decode("ascii")
            decoded_value = value.decode("ascii").lower()
        except UnicodeDecodeError as error:
            raise ContractViolation("Git checkout属性を確認できません") from error
        if decoded_attribute not in attributes or decoded_name not in name_set:
            raise ContractViolation("Git checkout属性を確認できません")
        values.setdefault(decoded_name, {})[decoded_attribute] = decoded_value
    if set(values) != set(names) or any(
        set(values[name]) != set(attributes) for name in names
    ):
        raise ContractViolation("Git checkout属性を確認できません")
    return values


def _index_eol_classifications(repository: Path) -> dict[str, str]:
    result = subprocess.run(
        ["git", "--no-replace-objects", "ls-files", "--eol", "-z"],
        cwd=repository,
        check=True,
        capture_output=True,
    )
    classifications: dict[str, str] = {}
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        metadata, separator, raw_name = record.partition(b"\t")
        fields = metadata.split()
        if not separator or not fields:
            raise ContractViolation("Git index EOL属性を確認できません")
        try:
            name = os.fsdecode(raw_name)
            index_class = fields[0].decode("ascii")
        except UnicodeDecodeError as error:
            raise ContractViolation("Git index EOL属性を確認できません") from error
        classifications[name] = index_class
    return classifications
