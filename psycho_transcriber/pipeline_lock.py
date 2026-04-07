"""Cross-process lock for the shared temp workspace."""

from __future__ import annotations

import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import config

try:
    import msvcrt
except ImportError:  # pragma: no cover - Windows project, fallback kept for portability.
    msvcrt = None


@contextmanager
def pipeline_lock() -> Iterator[None]:
    Path(config.LOG_FOLDER).mkdir(parents=True, exist_ok=True)
    lock_path = Path(config.LOG_FOLDER) / "pipeline.lock"
    start = time.monotonic()

    with lock_path.open("a+b") as lock_file:
        while True:
            try:
                if msvcrt is None:
                    break
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() - start > config.PIPELINE_LOCK_TIMEOUT_SEC:
                    raise RuntimeError("Pipeline lock timeout. Another transcription is still running.")
                time.sleep(1)

        try:
            yield
        finally:
            if msvcrt is not None:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
