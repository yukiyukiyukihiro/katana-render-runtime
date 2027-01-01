from __future__ import annotations

import os
import sys

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_runtime import fcntl


def release_eviction(job: Eviction) -> None:
    for _session, (_lock_path, descriptor, _identity_value) in job.retained_session_locks.items():
        try:
            if os.name == "nt" or fcntl is None:
                pass
            elif sys.platform.startswith("linux"):
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            else:
                fcntl.lockf(descriptor, fcntl.LOCK_UN)
        except OSError:
            pass
        os.close(descriptor)
    for _path, descriptor, _held_identity in reversed(job.held):
        os.close(descriptor)
