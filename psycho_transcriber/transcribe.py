"""Whisper transcription (phase 1, wave 2)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List

from openai import OpenAI

from . import config


client = OpenAI()


def _get_seg_value(seg, key: str) -> float:
    if isinstance(seg, dict):
        return float(seg[key])
    return float(getattr(seg, key))


def _get_seg_text(seg) -> str:
    if isinstance(seg, dict):
        return str(seg["text"])
    return str(getattr(seg, "text"))


def transcribe_chunk(chunk_path: Path, offset_seconds: float) -> List[Dict[str, object]]:
    last_err: Exception | None = None
    backoffs = [1, 2, 4]

    for delay in backoffs:
        try:
            with chunk_path.open("rb") as f:
                result = client.audio.transcriptions.create(
                    file=f,
                    model=config.MODEL,
                    response_format="verbose_json",
                )

            segments = []
            for seg in result.segments:
                segments.append(
                    {
                        "start": _get_seg_value(seg, "start") + offset_seconds,
                        "end": _get_seg_value(seg, "end") + offset_seconds,
                        "text": _get_seg_text(seg),
                    }
                )
            return segments
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            time.sleep(delay)

    raise RuntimeError(f"Не удалось транскрибировать {chunk_path}: {last_err}")
