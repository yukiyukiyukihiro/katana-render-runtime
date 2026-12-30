"""既定構成とホスト指定のNode.js構成で有効になる依存を照合する。"""

import os
import shlex
import subprocess


CARGO = shlex.split(os.environ.get("CARGO", "cargo"))
RUNTIME = "katana-render-runtime"
HOST_ONLY = ["--no-default-features", "--features", "node-mermaid"]
COMMON = {
    RUNTIME, "katana-render-contract", "katana-render-mermaid",
    "katana-diagram-bridge", "katana-svg-engine",
}
DEFAULT_RENDERERS = {
    "katana-render-drawio", "katana-render-html",
    "katana-render-mathjax", "katana-render-plantuml", "katana-js-runtime",
}


def graph(flags: list[str]) -> set[str]:
    result = subprocess.run(
        [*CARGO, "tree", "--locked", "-p", RUNTIME, "-e", "normal,build",
         "--prefix", "none", "--format", "{p}", *flags],
        stdout=subprocess.PIPE, text=True, check=True,
    )
    return {line.split()[0] for line in result.stdout.splitlines() if line.strip()}


def verify(embedded: set[str], node: set[str]) -> None:
    missing = (COMMON | DEFAULT_RENDERERS) - embedded
    if missing:
        raise ValueError(f"Default KRR lost dependencies: {sorted(missing)}")
    if COMMON - node:
        raise ValueError(f"Missing Node renderer dependencies: {sorted(COMMON - node)}")
    extra = node.intersection(DEFAULT_RENDERERS | {"v8", "rusty_v8"})
    if extra:
        raise ValueError(f"Unexpected Node renderer dependencies: {sorted(extra)}")


if __name__ == "__main__":
    verify(graph([]), graph(HOST_ONLY))
    subprocess.run(
        [*CARGO, "check", "--locked", "-p", RUNTIME, *HOST_ONLY, "--all-targets"],
        check=True,
    )
