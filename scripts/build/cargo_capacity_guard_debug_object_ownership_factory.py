"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
import shutil
import sys

from cargo_capacity_guard_build_script_ownership import (
    file_stamp,
)

from cargo_capacity_guard_debug_object_ownership_common import Query, _official_tool_pin


def create_debug_object_ownership(
    target: Path,
    query: Query,
    input_check: Callable[[], None],
    *,
    archives: bool = False,
    compact_query: Callable[[Sequence[Path]], Mapping[Path, tuple[str, ...]]] | None = None,
    compare_compact: bool = False,
) -> DebugObjectOwnership | None:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership
    if compare_compact and compact_query is None:
        raise ValueError("compact diagnostic comparison requires compact records")
    if (
        sys.platform != "darwin"
        or shutil.which("dsymutil") is None
        or shutil.which("xcrun") is None
    ):
        return None
    finder_path = Path("/usr/bin/xcrun")
    finder = _official_tool_pin(finder_path)
    tool = Path(query([str(finder.path), "--find", "dsymutil"]).strip())
    if (
        not tool.is_absolute()
        or tool.resolve() != tool
        or tool.name != "dsymutil"
        or file_stamp(finder.path.lstat()) != finder.stamp
    ):
        raise RuntimeError("debug consumer LLVM tool is not canonical")
    archive_tool = None
    if archives:
        archive = Path(query([str(finder.path), "--find", "ar"]).strip())
        if (
            not archive.is_absolute()
            or archive.resolve() != archive
            or archive.name != "ar"
            or file_stamp(finder.path.lstat()) != finder.stamp
        ):
            raise RuntimeError("debug consumer archive reader is not canonical")
        archive_tool = _official_tool_pin(archive)
    return DebugObjectOwnership(
        target, _official_tool_pin(tool), query, input_check, finder, archive_tool,
        compact_query, compare_compact
    )
