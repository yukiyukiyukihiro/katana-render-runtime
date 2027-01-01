"""分割したunittestの同一ディレクトリ内の継承と入口を静的に照合する。"""
from __future__ import annotations

import ast
from pathlib import PurePosixPath

from owned_python_bindings import mutates_unittest_attribute, statement_bound_names

from owned_python_suites import DEBUG_OBJECT_ENTRY, EXACT_MODULES, GROUPS, REQUIRED_OWNER_ENTRIES, SUPPORT_MODULES

Ref = tuple[str, str]

DEBUG_OBJECT_LLVM_CLASS = "ActualLLVMFiniteTransactionTests"
DEBUG_OBJECT_DECORATOR = ast.parse(
    'unittest.skipUnless(sys.platform == "darwin" and shutil.which("cargo-sweep") and '
    'shutil.which("xcrun"), "actual LLVM finite transaction requires macOS developer tools")',
    mode="eval",
).body


def posix_condition(node: ast.expr) -> bool:
    if not isinstance(node, ast.Call) or len(node.args) != 2 or node.keywords:
        return False
    return (ast.unparse(node.func), ast.unparse(node.args[0])) in {
        ("unittest.skipIf", "os.name == 'nt'"),
        ("unittest.skipUnless", "os.name == 'posix'"),
    }


class Suite:
    def __init__(self, modules: dict[str, ast.Module], entry: str) -> None:
        self.modules = modules
        self.entry = entry
        self.reached: set[Ref] = set()
        self.active: set[Ref] = set()

    def binding(self, module: str, name: str) -> ast.stmt:
        body = self.modules[module].body
        nested = [
            node for statement in body if isinstance(statement, ast.Try)
            for node in statement.body if isinstance(node, ast.ImportFrom)
        ]
        matches = [stmt for stmt in [*body, *nested] if name in statement_bound_names(stmt)]
        if len(matches) != 1 or any(mutates_unittest_attribute(stmt, {name}) for stmt in body):
            raise ValueError(name)
        return matches[0]

    def resolve(self, module: str, base: ast.expr) -> Ref:
        if isinstance(base, ast.Name):
            statement = self.binding(module, base.id)
            if isinstance(statement, ast.ClassDef):
                return module, base.id
            if isinstance(statement, ast.ImportFrom) and statement.module and not statement.level:
                return statement.module, next(a.name for a in statement.names if (a.asname or a.name) == base.id)
        if isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name):
            alias = base.value.id
            statement = self.binding(module, alias)
            if isinstance(statement, ast.Import):
                return next(a.name for a in statement.names if (a.asname or a.name) == alias), base.attr
        raise ValueError(ast.unparse(base))

    def decorators_valid(self, ref: Ref, cls: ast.ClassDef) -> bool:
        if self.entry != PurePosixPath(DEBUG_OBJECT_ENTRY).stem:
            return all(posix_condition(node) for node in cls.decorator_list)
        if ref == (self.entry, DEBUG_OBJECT_LLVM_CLASS):
            return len(cls.decorator_list) == 1 and ast.dump(
                cls.decorator_list[0], include_attributes=False
            ) == ast.dump(DEBUG_OBJECT_DECORATOR, include_attributes=False)
        return not cls.decorator_list

    def visit(self, ref: Ref) -> None:
        if ref == ("unittest", "TestCase") or ref in self.reached:
            return
        if ref in self.active:
            raise ValueError(ref)
        self.active.add(ref)
        cls = self.binding(*ref)
        if not isinstance(cls, ast.ClassDef) or not cls.bases or cls.keywords:
            raise ValueError(ref)
        if not self.decorators_valid(ref, cls):
            raise ValueError(ref)
        for base in cls.bases:
            self.visit(self.resolve(ref[0], base))
        self.reached.add(ref)
        self.active.remove(ref)

    @staticmethod
    def entry_imports(body: list[ast.stmt]) -> list[ast.ImportFrom]:
        imports: list[ast.ImportFrom] = []
        for statement in body:
            if isinstance(statement, ast.ImportFrom):
                imports.append(statement)
            elif isinstance(statement, ast.Try):
                imports.extend(node for node in statement.body if isinstance(node, ast.ImportFrom))
        return imports

    def check(self, prefix: str) -> set[str]:
        entry = self.entry
        for statement in self.modules[entry].body:
            if isinstance(statement, ast.ClassDef):
                self.visit((entry, statement.name))
        for statement in self.entry_imports(self.modules[entry].body):
            if (
                (statement.module or "").startswith(prefix)
                or (statement.module or "") in EXACT_MODULES.get(entry, set())
            ):
                for alias in statement.names:
                    self.binding(entry, alias.asname or alias.name)
                    if isinstance(self.binding(statement.module or "", alias.name), ast.FunctionDef):
                        continue
                    self.visit((statement.module or "", alias.name))
        if entry == PurePosixPath(DEBUG_OBJECT_ENTRY).stem:
            for name in ("DebugObjectOwnershipTests", DEBUG_OBJECT_LLVM_CLASS):
                if (entry, name) not in self.reached:
                    raise ValueError(name)
        expected = {
            (name, cls.name)
            for name, module in self.modules.items()
            if name.startswith(prefix) or name in EXACT_MODULES.get(entry, set())
            for cls in module.body if isinstance(cls, ast.ClassDef)
            if any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
                   for node in cls.body)
        }
        if not expected or not expected.issubset(self.reached):
            raise ValueError(expected - self.reached)
        return {module for module, _ in self.reached} | {entry}


Owner = tuple[str, frozenset[str]]


def test_owners(sources: dict[str, str]) -> tuple[dict[str, Owner], set[str]]:
    owners: dict[str, Owner] = {}
    broken: set[str] = set()
    for path, prefix in GROUPS.items():
        key = PurePosixPath(path)
        paths = {p.stem: name for name in sources if (p := PurePosixPath(name)).parent == key.parent
                 and p.suffix == ".py" and (p.stem.startswith(prefix) or p.stem in EXACT_MODULES.get(key.stem, set()) or name == path or
                 p.stem in SUPPORT_MODULES.get(prefix, set()))}
        has_split_module = any(
            PurePosixPath(name).stem.startswith(prefix) for name in sources
        )
        if (path not in sources and not has_split_module) or not paths:
            continue
        suite = Suite({name: ast.parse(sources[file]) for name, file in paths.items()}, key.stem)
        try:
            found = suite.check(prefix)
        except (KeyError, ValueError, StopIteration):
            broken.update(paths.values())
        else:
            for name in found:
                owners[paths[name]] = (path, frozenset(cls for mod, cls in suite.reached if name == mod))
    for path, entry in REQUIRED_OWNER_ENTRIES.items():
        if path in sources and owners.get(path, (None, frozenset()))[0] != entry:
            broken.add(path)
    return owners, broken
