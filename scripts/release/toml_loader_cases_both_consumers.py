from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import unittest
from toml_loader_cases_support import SCRIPT


class BothConsumersCases(unittest.TestCase):
    def test_both_consumers_file_load_from_other_cwd_and_preserve_paths(self) -> None:
        release = str(SCRIPT.resolve().parent)
        program = """import contextlib, importlib, importlib.util, json, pathlib, sys
from unittest.mock import patch
release = pathlib.Path(sys.argv[1])
before = sys.path.copy()
original = importlib.import_module
def no_host(name, package=None):
    if name in {'tomllib', 'tomli'}:
        raise ModuleNotFoundError(name=name)
    return original(name, package)
for phase in ('normal', 'fallback'):
    context = contextlib.nullcontext() if phase == 'normal' else patch.object(importlib, 'import_module', no_host)
    decoders = []
    with context:
        for filename in ('update_usvg_skrifa_pair.py', 'verify_dependency_freshness.py'):
            name = phase + '_' + filename.removesuffix('.py')
            spec = importlib.util.spec_from_file_location(name, release / filename)
            if spec is None or spec.loader is None:
                raise RuntimeError('consumer loader missing')
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            if module.tomllib.loads('value = 7') != {'value': 7}:
                raise RuntimeError('wrong parser result')
            decoders.append(module.tomllib.TOMLDecodeError)
    if decoders[0] is not decoders[1]:
        raise RuntimeError('consumer decode-error identity differs')
    if phase == 'fallback' and not decoders[0].__module__.startswith('_tomli'):
        raise RuntimeError('fallback did not select the vendored parser')
if before != sys.path:
    raise RuntimeError('consumer path mutation leaked')
print(json.dumps({'loaded': 4, 'pathStable': True, 'decodeIdentity': True}))
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-c", program, release], cwd=directory, env={**os.environ, "PYTHONPATH": ""}, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), {"loaded": 4, "pathStable": True, "decodeIdentity": True})
