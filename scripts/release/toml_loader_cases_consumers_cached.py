from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import unittest
from toml_loader_cases_support import SCRIPT


class ConsumersCachedCases(unittest.TestCase):
    def test_consumers_reject_cached_foreign_helper_without_invoking_or_deleting_it(self) -> None:
        program = """import importlib.util, json, pathlib, sys, types
release = pathlib.Path(sys.argv[1])
filename, spoof = sys.argv[2:]
foreign = types.ModuleType('toml_loader')
foreign.__file__ = str(release / 'toml_loader.py') if spoof == 'yes' else str(pathlib.Path.cwd() / 'foreign-toml-loader.py')
calls = []
def foreign_factory():
    calls.append('called')
    raise RuntimeError('foreign helper factory invoked')
foreign.load_toml_parser = foreign_factory
sys.modules['toml_loader'] = foreign
before = sys.path.copy()
name = 'foreign_helper_' + filename.removesuffix('.py')
spec = importlib.util.spec_from_file_location(name, release / filename)
if spec is None or spec.loader is None:
    raise RuntimeError('consumer loader missing')
module = importlib.util.module_from_spec(spec)
sys.modules[name] = module
try:
    spec.loader.exec_module(module)
except ImportError:
    pass
else:
    raise RuntimeError('foreign helper was not rejected')
if calls or sys.modules['toml_loader'] is not foreign or sys.path != before:
    raise RuntimeError('factory ran or cached helper/path was changed')
print(json.dumps({'rejected': True, 'factoryCalled': False, 'cachePreserved': True, 'pathStable': True}))
"""
        for filename in ("update_usvg_skrifa_pair.py", "verify_dependency_freshness.py"):
            for spoof in ("no", "yes"):
                with self.subTest(filename=filename, spoof=spoof):
                    with tempfile.TemporaryDirectory() as directory:
                        result = subprocess.run([sys.executable, "-c", program, str(SCRIPT.resolve().parent), filename, spoof], cwd=directory, env={**os.environ, "PYTHONPATH": ""}, capture_output=True, text=True, check=False)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout), {"rejected": True, "factoryCalled": False, "cachePreserved": True, "pathStable": True})

    def test_vendored_parent_path_and_spoofed_child_are_refused_before_external_code(self) -> None:
        program = r"""import importlib, importlib.util, json, pathlib, sys, types
from unittest.mock import patch
helper, mode, directory = sys.argv[1:]
root = pathlib.Path(directory)
external = root / 'external'
external.mkdir()
marker = root / 'executed.txt'
(external / '__init__.py').write_text('# foreign parent package')
(external / '_parser.py').write_text('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("foreign import executed")\nTOMLDecodeError = ValueError\ndef loads(source): return {}\n')
spec = importlib.util.spec_from_file_location('vendor_parent_cache_subject', helper)
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)
if mode == 'child-spoof':
    foreign = types.ModuleType('_tomli._parser')
    foreign.__file__ = str(pathlib.Path(helper).with_name('_tomli') / '_parser.py')
    foreign.TOMLDecodeError = ValueError
    def foreign_loads(source):
        marker.write_text('foreign loads executed')
        return {}
    foreign.loads = foreign_loads
    key = '_tomli._parser'
elif mode == 're-spoof':
    import re
    foreign = types.ModuleType('_tomli._re')
    foreign.__file__ = str(pathlib.Path(helper).with_name('_tomli') / '_re.py')
    foreign.RE_DATETIME = re.compile('(?!)')
    foreign.RE_LOCALTIME = re.compile('(?!)')
    foreign.RE_NUMBER = re.compile('[0-9]+')
    def foreign_match(*args):
        marker.write_text('foreign regex callback executed')
        return 1
    foreign.match_to_datetime = foreign_match
    foreign.match_to_localtime = foreign_match
    foreign.match_to_number = foreign_match
    key = '_tomli._re'
else:
    foreign = types.ModuleType('_tomli')
    foreign.__file__ = str(pathlib.Path(helper).with_name('_tomli') / '__init__.py') if mode == 'parent-spoof' else str(external / '__init__.py')
    foreign.__path__ = [str(external)]
    key = '_tomli'
sys.modules[key] = foreign
original = importlib.import_module
def no_host(name, package=None):
    if name in {'tomllib', 'tomli'}:
        raise ModuleNotFoundError(name=name)
    return original(name, package)
before = sys.path.copy()
try:
    with patch.object(importlib, 'import_module', no_host):
        parser = subject.load_toml_parser()
        parser.loads('key = 1')
except ImportError:
    pass
else:
    raise RuntimeError('foreign vendored parser was admitted')
if marker.exists() or sys.modules[key] is not foreign or sys.path != before:
    raise RuntimeError('foreign code executed or cache/path changed')
print(json.dumps({'rejected': True, 'externalCodeCalled': False, 'cachePreserved': True, 'pathStable': True}))
"""
        for mode in ("parent-foreign", "parent-spoof", "child-spoof", "re-spoof"):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as directory:
                    result = subprocess.run([sys.executable, "-c", program, str(SCRIPT.resolve()), mode, directory], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"rejected": True, "externalCodeCalled": False, "cachePreserved": True, "pathStable": True})
