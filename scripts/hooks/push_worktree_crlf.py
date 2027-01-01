from __future__ import annotations

import os


def _is_builtin_crlf_materialization(
    committed: bytes,
    actual: bytes,
    attributes: dict[str, str],
    configuration: dict[str, str],
    index_eol: str | None,
) -> bool:
    if not committed or b"\0" in committed or b"\r" in committed or b"\n" not in committed:
        return False
    if actual != committed.replace(b"\n", b"\r\n"):
        return False
    if attributes.get("filter") not in ("unspecified", "unset"):
        return False
    if attributes.get("working-tree-encoding") not in ("unspecified", "unset"):
        return False

    text = attributes.get("text")
    eol = attributes.get("eol")
    autocrlf = configuration.get("core.autocrlf")
    core_eol = configuration.get("core.eol")
    if text not in ("set", "auto", "unspecified"):
        return False
    if eol not in ("crlf", "lf", "input", "unspecified"):
        return False
    if autocrlf not in (
        None,
        "true",
        "yes",
        "on",
        "1",
        "false",
        "no",
        "off",
        "0",
        "input",
    ):
        return False
    if core_eol not in (None, "crlf", "lf", "native"):
        return False
    if eol in ("lf", "input") or text == "unset":
        return False

    if text == "unspecified":
        if eol == "crlf":
            auto_text = False
        elif autocrlf == "true":
            auto_text = True
        else:
            return False
    else:
        auto_text = text == "auto"

    if auto_text and index_eol != "i/lf":
        return False
    if eol == "crlf":
        return True
    if autocrlf == "input":
        return False
    if autocrlf == "true":
        return True
    effective_core_eol = core_eol or "native"
    if effective_core_eol == "crlf":
        return True
    if effective_core_eol == "native":
        return os.linesep == "\r\n"
    return False
