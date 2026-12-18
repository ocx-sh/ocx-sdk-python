"""Creating the output files of a download or an extraction."""

from __future__ import annotations

import os
from pathlib import Path
from typing import IO


def create_new(path: Path) -> IO[bytes]:
    """Create `path` for writing, mode `0600`, and fail when anything is there already.

    `O_EXCL` refuses an existing file and a symlink, dangling or not, so nothing is written through a link that
    another user planted; `O_NOFOLLOW` repeats that where the platform has it.

    Raises:
        FileExistsError: Something exists at `path`.
        OSError: The file cannot be created.
    """
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    return os.fdopen(os.open(path, flags, 0o600), "wb")
