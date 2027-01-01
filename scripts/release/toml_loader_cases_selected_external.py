from __future__ import annotations
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from toml_loader_cases_support import LOADER, REAL_IMPORT, no_host_toml, parser_module


class SelectedExternalCases(unittest.TestCase):
    def test_stdlib_is_selected_before_external(self) -> None:
        module = parser_module("tomllib")
        with patch.object(LOADER.importlib, "import_module", return_value=module) as resolver:
            parser = LOADER.load_toml_parser()
        self.assertEqual(resolver.call_args_list, [unittest.mock.call("tomllib")])
        self.assertIs(parser.TOMLDecodeError, module.TOMLDecodeError)
        self.assertEqual(parser.loads("key = 1"), {"selected": "tomllib", "source": "key = 1"})

    def test_external_is_selected_only_after_missing_stdlib(self) -> None:
        module = parser_module("tomli")
        seen: list[str] = []

        def resolve(name: str, package: str | None = None) -> ModuleType:
            seen.append(name)
            if name == "tomllib":
                raise ModuleNotFoundError(name=name)
            return module

        with patch.object(LOADER.importlib, "import_module", resolve):
            parser = LOADER.load_toml_parser()
        self.assertEqual(seen, ["tomllib", "tomli"])
        self.assertIs(parser.TOMLDecodeError, module.TOMLDecodeError)
        self.assertEqual(parser.loads("value = 2"), {"selected": "tomli", "source": "value = 2"})

    def test_vendored_identity_parse_errors_and_path_restoration(self) -> None:
        before = sys.path.copy()
        with patch.object(LOADER.importlib, "import_module", no_host_toml):
            parser = LOADER.load_toml_parser()
        vendor = REAL_IMPORT("_tomli._parser")
        self.assertIs(parser.TOMLDecodeError, vendor.TOMLDecodeError)
        self.assertEqual(parser.loads("key = 'single quoted'\n"), {"key": "single quoted"})
        with self.assertRaises(parser.TOMLDecodeError):
            parser.loads("[")
        self.assertEqual(sys.path, before)

    def test_factory_does_not_latch_a_previous_selected_parser(self) -> None:
        with patch.object(LOADER.importlib, "import_module", return_value=parser_module("tomllib")):
            normal = LOADER.load_toml_parser()
        with patch.object(LOADER.importlib, "import_module", no_host_toml):
            fallback = LOADER.load_toml_parser()
        self.assertEqual(normal.loads("key = 1"), {"selected": "tomllib", "source": "key = 1"})
        self.assertEqual(fallback.loads("key = 1"), {"key": 1})
        self.assertIsNot(normal.TOMLDecodeError, fallback.TOMLDecodeError)

    def test_cached_external_module_still_uses_the_current_resolver(self) -> None:
        module = parser_module("tomli")
        with patch.dict(sys.modules, {"tomli": module}):
            with patch.object(LOADER.importlib, "import_module", no_host_toml):
                parser = LOADER.load_toml_parser()
        self.assertEqual(parser.loads("cached = true"), {"cached": True})

    def test_builtins_patch_alone_does_not_force_cached_module_absence(self) -> None:
        import builtins

        original = builtins.__import__

        def reject(name: str, globals: dict[str, object] | None = None, locals: dict[str, object] | None = None, fromlist: tuple[str, ...] = (), level: int = 0) -> ModuleType:
            if name in {"tomllib", "tomli"}:
                raise ModuleNotFoundError(name=name)
            return original(name, globals, locals, fromlist, level)

        with patch.dict(sys.modules, {"tomllib": parser_module("cached-stdlib")}):
            with patch.object(builtins, "__import__", reject):
                parser = LOADER.load_toml_parser()
        self.assertEqual(parser.loads("value = 1"), {"selected": "cached-stdlib", "source": "value = 1"})

    def test_internal_import_failure_is_not_treated_as_parser_absence(self) -> None:
        for name in ("tomllib", "tomli"):
            with self.subTest(name=name):
                def resolve(selected: str, package: str | None = None, missing: str = name) -> ModuleType:
                    if selected == "tomllib" and missing == "tomli":
                        raise ModuleNotFoundError(name=selected)
                    raise ModuleNotFoundError(name="broken_parser_dependency")

                with patch.object(LOADER.importlib, "import_module", resolve):
                    with self.assertRaises(ModuleNotFoundError) as caught:
                        LOADER.load_toml_parser()
                self.assertEqual(caught.exception.name, "broken_parser_dependency")

    def test_invalid_interface_does_not_fall_back(self) -> None:
        for field, value in (("loads", None), ("TOMLDecodeError", object), ("TOMLDecodeError", 3)):
            with self.subTest(field=field, value=value):
                module = parser_module("tomllib")
                setattr(module, field, value)
                with patch.object(LOADER.importlib, "import_module", return_value=module) as resolver:
                    with self.assertRaises(ImportError):
                        LOADER.load_toml_parser()
                self.assertEqual(resolver.call_count, 1)

    def test_foreign_vendored_cache_is_rejected_and_path_restored(self) -> None:
        module = parser_module("_tomli._parser")
        module.__file__ = str(Path(tempfile.gettempdir()) / "foreign-parser.py")
        before = sys.path.copy()
        with patch.dict(sys.modules, {"_tomli._parser": module}):
            with patch.object(LOADER.importlib, "import_module", no_host_toml):
                with self.assertRaisesRegex(ImportError, "outside the owned"):
                    LOADER.load_toml_parser()
        self.assertEqual(sys.path, before)

    def test_failed_vendored_import_restores_path(self) -> None:
        before = sys.path.copy()

        def missing(name: str, package: str | None = None) -> ModuleType:
            raise ModuleNotFoundError(name=name)

        with patch.object(LOADER.importlib, "import_module", missing):
            with self.assertRaises(ModuleNotFoundError):
                LOADER.load_toml_parser()
        self.assertEqual(sys.path, before)
