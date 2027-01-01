from __future__ import annotations
import os


POSIX_FILE_ACCESS = (
    os.name == "posix"
    and bool(getattr(os, "O_NOFOLLOW", 0))
    and bool(getattr(os, "O_DIRECTORY", 0))
    and os.open in getattr(os, "supports_dir_fd", set())
)
