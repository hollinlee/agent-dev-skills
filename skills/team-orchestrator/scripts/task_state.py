"""Serialize supervisor and CLI updates without leaving a lock on process exit."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


@contextmanager
def state_file_lock(directory: Path):
    # Windows cannot remove an open file during governed cleanup.
    lock = directory.parent / f".{directory.name}.lock" if os.name == "nt" else directory / ".state.lock"
    with lock.open("a+b") as fh:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield  # closing the handle releases the lock, including on exceptions


def save_json(path: Path, data: dict) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(path)
