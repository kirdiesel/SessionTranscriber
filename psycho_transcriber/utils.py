"""Utility helpers for IO, validation, and process calls."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import List

from . import config


def ensure_dirs() -> None:
    Path(config.INPUT_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.OUTPUT_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.LOG_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.TMP_FOLDER).mkdir(parents=True, exist_ok=True)


def check_ffmpeg_available() -> None:
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("ffmpeg не найден в PATH. Установите ffmpeg и повторите.")


def check_api_key() -> None:
    if not config.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY не установлен. Задайте переменную окружения.")


def find_single_webm(input_dir: str) -> Path:
    paths: List[Path] = [p for p in Path(input_dir).iterdir() if p.is_file() and p.suffix.lower() == ".webm"]
    if len(paths) == 0:
        raise RuntimeError("В папке input/ не найден .webm файл.")
    if len(paths) > 1:
        raise RuntimeError("В папке input/ найдено несколько .webm файлов. Оставьте один.")
    return paths[0]


def file_size_bytes(path: Path) -> int:
    return path.stat().st_size


def get_media_duration_seconds(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Не удалось получить длительность через ffprobe: {result.stderr}")
    return float(result.stdout.strip())


def warn(message: str) -> None:
    logging.warning(message)


def extract_audio(input_webm: Path, wav_path: Path) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_webm),
        "-vn",
        "-acodec",
        config.AUDIO_CODEC,
        "-ar",
        str(config.AUDIO_SAMPLE_RATE),
        "-ac",
        str(config.AUDIO_CHANNELS),
        str(wav_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Ошибка ffmpeg: {result.stderr}")


def format_timestamp(seconds: float) -> str:
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h:02d}:{m:02d}:{s:02d}"
