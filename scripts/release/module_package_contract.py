"""分離済みの配布物を、実際に資産を所有するクレートごとに検証する。"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Collection
from pathlib import Path
from tarfile import TarFile

from module_asset_provenance import OWNED

RUNTIME = Path("crates/katana-render-runtime")
GENERATED = "src/markdown/diagram_runtime/generated"
BUNDLES = {
    "katana-render-mermaid": ("mermaid", "zenuml"),
    "katana-render-drawio": ("drawio",),
    "katana-render-mathjax": ("mathjax",),
}
RESOURCES = {
    "katana-render-mermaid": "src/markdown/generated/zenuml-runtime-assets.bin.br",
    "katana-render-drawio": "src/markdown/drawio_renderer/generated/drawio-resources.bin.br",
    "katana-render-html": "src/renderer/backends/html_runtime/dom_bootstrap.js",
}
MERMAID_JS = "/".join(("vendor", "mermaid", *OWNED["mermaid"][1:]))
RAW_IMAGES = "src/markdown/drawio_renderer/js_runtime/resources/img/"
PROBES = (
    "assets/test-fixtures/font-probes/recursive-latin-crsv-normal.ttf",
    "assets/test-fixtures/font-probes/native-class-ja-probe.svg",
    "assets/test-fixtures/font-probes/licenses/Recursive-OFL-1.1.txt",
)
Read = Callable[[str], bytes]
HTML = "katana-render-html"
BOOTSTRAP = "src/renderer/backends/html_runtime/bootstrap/"
BOOTSTRAP_BUILD_SHA = "361bdc9067fcaa64d177f940be167d77c6b0d09e81c7c613365166ef45188c5f"
BOOTSTRAP_LIST_SHA = "0911eb0dfec04d4943549f95e88a54575a332f7b570a02846b67653c724c92b2"


def verify_runtime(files: Collection[str]) -> None:
    missing = set(PROBES).difference(files)
    if missing:
        raise ValueError(f"missing KRR probe fixtures: {sorted(missing)}")
    for path in files:
        if (path.startswith((RAW_IMAGES, BOOTSTRAP, GENERATED + "/")) or path in RESOURCES.values()
                or path.endswith(("/plantuml.jar", "/mermaid.min.js", "/mermaid.min.js.br"))):
            raise ValueError(f"duplicate or uncompressed resource in KRR: {path}")


def verify_bundles(names: tuple[str, ...], read: Read) -> None:
    expected = set()
    for name in names:
        file = f"{name}-runtime.min.js"
        data = read(f"{GENERATED}/{file}")
        if not data:
            raise ValueError(f"empty bundle: {file}")
        expected.add(f"{hashlib.sha256(data).hexdigest()}  {file}")
    rows = read(f"{GENERATED}/runtime-bundles.sha256").decode("ascii").splitlines()
    if len(rows) != len(expected) or set(rows) != expected:
        raise ValueError(f"bundle checksums differ: {names}")


def verify_plantuml(root: Path, files: Collection[str], read: Read) -> None:
    manifests = [p for p in files if re.fullmatch(r"vendor/plantuml/[0-9.]+/plantuml\.jar\.sha256", p)]
    if len(manifests) != 1 or any(p.endswith(".jar") for p in files):
        raise ValueError("PlantUML requires one checksum manifest and no JAR")
    from freshness_js import runtime_assets
    current, = (asset.current for asset in runtime_assets(root) if asset.name.startswith("plantuml|"))
    path = manifests[0]
    if path != f"vendor/plantuml/{current}/plantuml.jar.sha256":
        raise ValueError("PlantUML version differs from the runtime catalog")
    expected = (root / RUNTIME / path).read_bytes()
    if not re.fullmatch(rb"[a-f0-9]{64}  plantuml\.jar\n?", expected) or read(path) != expected:
        raise ValueError("PlantUML checksum differs")


def join_bootstrap(parts: list[bytes]) -> bytes:
    # HTMLのbuild.rsと同じ境界で、構文検査用に閉じたオブジェクトを一つの宣言へ戻す。
    left, right = b"};\n", b"const __krrElementPrototype = {\n"
    if len(parts) != 24 or not all(parts):
        raise ValueError("incomplete DOM bootstrap")
    if not parts[6].endswith(left) or not parts[7].startswith(right):
        raise ValueError("invalid DOM bootstrap boundary")
    return b"".join([*parts[:6], parts[6].removesuffix(left), parts[7].removeprefix(right), *parts[8:]])


def html_bootstrap(files: Collection[str], read: Read) -> bytes:
    name = RESOURCES[HTML]
    assets = {path for path in files if path.startswith(BOOTSTRAP)}
    if not assets and name in files:
        return read(name)
    if name in files or "build.rs" not in files or BOOTSTRAP + "sources.list" not in assets:
        raise ValueError("missing or ambiguous DOM bootstrap inputs")
    manifest = read(BOOTSTRAP + "sources.list")
    if (hashlib.sha256(read("build.rs")).hexdigest() != BOOTSTRAP_BUILD_SHA
            or hashlib.sha256(manifest).hexdigest() != BOOTSTRAP_LIST_SHA):
        raise ValueError("unreviewed DOM bootstrap build or source order")
    names = [BOOTSTRAP + item for item in manifest.decode("utf-8").splitlines()]
    if assets != {*names, BOOTSTRAP + "sources.list"}:
        raise ValueError("incomplete or unexpected DOM bootstrap inputs")
    return join_bootstrap([read(path) for path in names])


def repository_html_bootstrap(root: Path) -> bytes:
    directory = root / RUNTIME / BOOTSTRAP
    manifest_path = directory / "sources.list"
    if not manifest_path.is_file():
        raise ValueError("KRR DOM bootstrap manifest is missing")
    manifest = manifest_path.read_bytes()
    if hashlib.sha256(manifest).hexdigest() != BOOTSTRAP_LIST_SHA:
        raise ValueError("KRR DOM bootstrap source order is unreviewed")
    names = manifest.decode("utf-8").splitlines()
    parts = []
    for name in names:
        path = directory / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"KRR DOM bootstrap fragment is missing: {name}")
        parts.append(path.read_bytes())
    return join_bootstrap(parts)


def verify_resource(root: Path, name: str, read: Read) -> None:
    expected = (root / RUNTIME / name).read_bytes()
    if not expected or read(name) != expected:
        raise ValueError(f"owned resource differs from KRR: {name}")


def verify_owner(root: Path, owner: str, files: Collection[str], read: Read) -> None:
    if any(p.startswith(RAW_IMAGES) for p in files):
        raise ValueError(f"raw images in {owner}")
    if owner in BUNDLES:
        verify_bundles(BUNDLES[owner], read)
    if owner == HTML:
        actual = html_bootstrap(files, read)
        expected = repository_html_bootstrap(root)
        if actual != expected:
            raise ValueError(f"owned resource differs from KRR: {RESOURCES[owner]}")
    elif owner in RESOURCES:
        verify_resource(root, RESOURCES[owner], read)
    if owner == "katana-render-mermaid":
        verify_resource(root, MERMAID_JS + ".br", read)
    if owner == "katana-render-plantuml":
        verify_plantuml(root, files, read)


def verify_archive(root: Path, owner: str, version: str, tar: TarFile) -> None:
    prefix = f"{owner}-{version}/"
    files = {}
    for member in tar.getmembers():
        if member.isdir():
            continue
        name = member.name.removeprefix(prefix)
        if (not member.name.startswith(prefix) or not member.isfile() or name in files
                or ".." in name.split("/") or name.startswith("/")):
            raise ValueError(f"unexpected archive entry in {owner}: {name}")
        files[name] = member

    def read(name: str) -> bytes:
        member = files.get(name)
        stream = tar.extractfile(member) if member is not None else None
        if stream is None:
            raise ValueError(f"missing {owner} resource: {name}")
        with stream:
            return stream.read()

    if owner == HTML and version == "0.4.28" and RESOURCES[HTML] in files:
        raise ValueError("expected split DOM bootstrap in HTML 0.4.28")
    verify_owner(root, owner, files.keys(), read)
