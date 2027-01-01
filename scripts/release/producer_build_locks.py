from __future__ import annotations

import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path
from collections.abc import Iterator
import html_performance_transport_scratch as transport_scratch


@contextmanager
def candidate_build_locks(root: Path) -> Iterator[None]:
    hooks = str(Path(__file__).resolve().parents[1] / "hooks")
    sys.path.insert(0, hooks)
    try:
        from local_review_lock import review_lock
    finally:
        sys.path.remove(hooks)
    with ExitStack() as locks:
        lock_paths = (
            root / ".moon/cache/krr-terminal-report.lock",
            root / "tmp/quality/standalone-performance-coverage/root-nextest-producer.lock",
            root / "tmp/.managed-validation-output.html-stage90.lock",
        )
        for path in lock_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
        for path in lock_paths:
            locks.enter_context(review_lock(path))
        transport_scratch.recover_transport_scratch(root / "tmp")
        yield
