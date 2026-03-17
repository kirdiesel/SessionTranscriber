"""Audio chunking (phase 1, wave 2)."""

from __future__ import annotations

from pathlib import Path
from typing import List

from pydub import AudioSegment

from . import config
from .utils import ensure_dirs


def split_audio(wav_path: Path) -> List[Path]:
    ensure_dirs()
    audio = AudioSegment.from_wav(wav_path)
    chunk_len_ms = config.CHUNK_MINUTES * 60 * 1000

    chunk_paths: List[Path] = []
    idx = 1
    for start_ms in range(0, len(audio), chunk_len_ms):
        end_ms = min(start_ms + chunk_len_ms, len(audio))
        chunk = audio[start_ms:end_ms]
        chunk_name = f"chunk_{idx:03d}.wav"
        chunk_path = Path(config.TMP_FOLDER) / chunk_name
        chunk.export(chunk_path, format="wav")
        chunk_paths.append(chunk_path)
        idx += 1

    return chunk_paths
