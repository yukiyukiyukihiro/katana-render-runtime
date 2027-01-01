from __future__ import annotations
import importlib
import importlib.util
from pathlib import Path
from types import ModuleType


SCRIPT = Path(__file__).with_name("toml_loader.py")


SPEC = importlib.util.spec_from_file_location("release_toml_loader_test_subject", SCRIPT)


if SPEC is None or SPEC.loader is None:
    raise ImportError("shared TOML loader cannot be loaded")


LOADER = importlib.util.module_from_spec(SPEC)


SPEC.loader.exec_module(LOADER)


REAL_IMPORT = importlib.import_module


class ParserModule(ModuleType):
    TOMLDecodeError = ValueError

    def loads(self, source: str) -> object:
        return {"selected": self.__name__, "source": source}


def parser_module(name: str) -> ModuleType:
    return ParserModule(name)


def no_host_toml(name: str, package: str | None = None) -> ModuleType:
    if name in {"tomllib", "tomli"}:
        raise ModuleNotFoundError(name=name)
    return REAL_IMPORT(name, package)
