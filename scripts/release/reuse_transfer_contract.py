from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from reuse_policy_transitions import cache_only_collector_change
from reuse_transfer_pins import _REVIEWED_TRANSFERS
from reuse_validation_changes import VALIDATION_COHORT_ADDITIONS, VALIDATION_COHORT_CHANGES


def known_auth_program_change(path: str, old: bytes, current: bytes) -> bool:
    """この移行でレビューする認証・輸送コードの実体だけを許可する。"""
    import ast
    import inspect
    from reuse_source_differences import _specific_source_changes
    from reuse_validation_cohort import validation_cohort_change

    if path == "scripts/release/html_performance_source_reuse.py":
        old_sha = hashlib.sha256(old).hexdigest()
        current_sha = hashlib.sha256(current).hexdigest()
        history = ("8c3503e588e2e7ab93770a86c4e1ffb0c10ea463e2d98c808d2e6fef1a6895bd",
                   "d3d6a94ad5cb0465a46cf0b98fb74a4fe9cb46c5a9ac5a72ca9fa4824e762015",
                   "e11014eb370b864d812928235c7b033fca37acb8f2e0d8341bfd86c55c2672b2",
                   "37c6a3b87c0d5367d2144b8850f9cd7b97294e92fe32886fbb408768033d3ad2",
                   "0bde8075042a47d5601044e860d997f49e8aaf85a8b67a1c6ea862e37df90844",
                   "10225a74072a6d30b58ca01d3a6e93f0797d75bc1b700b963c725bc4192a8384",
                   "4a57d835945ea1b095b039fa565f80fbc01ee7e5d231bad1c7c560c53d94d6b0",
                   "d92d9865cd7e501fccf45202d3eaee6df795f2f0d27bf0cc9d6d284ca5aa4099")
        if old_sha in history:
            return (current == Path(__file__).with_name("html_performance_source_reuse.py").read_bytes()
                    or current_sha == "85d9ff1f649fcef4b85cdd7634b4ce4c711a4e567d7203eecbea33793954b4eb"
                    or current_sha in history[history.index(old_sha) + 1:])
        if old_sha != "847b5541ecc81d533eaf510e1675b7a2b667853a7dc8793f34387470d9dce426":
            return False
        if current_sha in {
            "3b98d203dd23f65513ab4d4cb60af4b63ca49ff2468705c34982b588877c9e97",
            "3fee6e9a540c90a10ad8f02cd95e6edddaf4b929c69f66cb2a4643a7b96594ae",
            "ddc12b9fc326b4fea119ccbcc807dbff65031bb9a35ae1cf44487ecabbd23796",
            "9a39e0d8b2fa2f3bf78504f29cdfa68d1db71028c109de9712fd698486a8bd1f",
            "dbf7f198d1dbc28ca3a8067af0fde153640f4208d4c9bc18c73896e137668055",
            "d3d6a94ad5cb0465a46cf0b98fb74a4fe9cb46c5a9ac5a72ca9fa4824e762015",
        }:
            return True
        if current != Path(__file__).with_name("html_performance_source_reuse.py").read_bytes():
            return False
        old_tree = ast.parse(old)
        current_tree = ast.parse(current)
        additions = {"cache_only_collector_change", "known_auth_program_change", "_specific_source_changes",
                     "validation_cohort_change"}
        definitions = [node for node in current_tree.body
                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in additions]
        if len(definitions) != len(additions) or {node.name for node in definitions} != additions:
            return False
        trusted: dict[str, Callable[..., object]] = {
            "cache_only_collector_change": cache_only_collector_change,
            "known_auth_program_change": known_auth_program_change,
            "_specific_source_changes": _specific_source_changes,
            "validation_cohort_change": validation_cohort_change,
        }
        for node in definitions:
            actual = ast.dump(node, include_attributes=False)
            expected_nodes = ast.parse(inspect.getsource(trusted[node.name])).body
            if len(expected_nodes) != 1 or actual != ast.dump(expected_nodes[0], include_attributes=False):
                return False
        old_validators = [node for node in old_tree.body
                          if isinstance(node, ast.FunctionDef) and node.name == "validate_reuse_source"]
        current_validators = [node for node in current_tree.body
                              if isinstance(node, ast.FunctionDef) and node.name == "validate_reuse_source"]
        if len(old_validators) != 1 or len(current_validators) != 1:
            return False
        current_validator = current_validators[0]
        fragment = ast.get_source_segment(current.decode("utf8"), current_validator)
        if fragment is None:
            return False
        replacements = (
            ("    approved_changes, new_test_files = _specific_source_changes(\n        root, measured_head, current, measured, old_modes, new_modes, git_bytes,\n        allow_test_changes=allow_test_changes,\n    )\n    old_checked = {path: mode for path, mode in old_modes.items()\n", "    old_checked = {path: mode for path, mode in old_modes.items()\n"),
            ("    new_checked = {path: mode for path, mode in new_modes.items()\n                   if (program_records is None or not is_program(path)) and path not in new_test_files}\n", "    new_checked = {path: mode for path, mode in new_modes.items()\n                   if program_records is None or not is_program(path)}\n"),
            ("    current_checked = {path for path in current\n                       if (program_records is None or not is_program(path)) and path not in new_test_files}\n", "    current_checked = {path for path in current if program_records is None or not is_program(path)}\n"),
            ("    test_changes = set(changed) - ALLOWED - program_changes - approved_changes\n", "    test_changes = set(changed) - ALLOWED - program_changes\n"),
            ("    if any(old_modes.get(path) != \"100644\" for path in changed\n           if path not in program_changes and path not in new_test_files):\n", "    if any(old_modes.get(path) != \"100644\" for path in changed if path not in program_changes):\n"),
            ("                              bool(test_changes or new_test_files), bool(program_changes))", "                              bool(test_changes), bool(program_changes))"),
        )
        for added, original in replacements:
            if fragment.count(added) != 1:
                return False
            fragment = fragment.replace(added, original, 1)
        normalized = ast.parse(fragment).body
        if len(normalized) != 1 or ast.dump(normalized[0], include_attributes=False) != ast.dump(
                old_validators[0], include_attributes=False):
            return False
        current_tree.body = [old_validators[0] if node is current_validator else node
                             for node in current_tree.body]
        current_tree.body = [node for node in current_tree.body
                             if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                             or node.name not in additions]
        constants = {"VALIDATION_COHORT_ADDITIONS": VALIDATION_COHORT_ADDITIONS,
                     "VALIDATION_COHORT_CHANGES": VALIDATION_COHORT_CHANGES}
        for name, value in constants.items():
            nodes = [node for node in current_tree.body if isinstance(node, ast.AnnAssign)
                     and isinstance(node.target, ast.Name) and node.target.id == name]
            if len(nodes) != 1 or nodes[0].value is None or ast.literal_eval(nodes[0].value) != value:
                return False
            current_tree.body.remove(nodes[0])
        return ast.dump(old_tree, include_attributes=False) == ast.dump(current_tree, include_attributes=False)
    expected = _REVIEWED_TRANSFERS.get(path)
    if expected is None or expected[0] != hashlib.sha256(old).hexdigest():
        return False
    allowed = expected[1]
    current_sha = hashlib.sha256(current).hexdigest()
    return current_sha in allowed if isinstance(allowed, frozenset) else current_sha == allowed
