"""Utility helpers for IO, validation, and process calls."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import List, Dict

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


def merge_adjacent_by_role(segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
    if not segments:
        return segments

    merged: List[Dict[str, object]] = []
    for seg in segments:
        role = seg.get("role_label") or "Спикер"
        if not merged:
            seg["role_label"] = role
            merged.append(seg)
            continue

        prev = merged[-1]
        prev_role = prev.get("role_label") or "Спикер"
        if prev_role == role:
            prev["end"] = seg.get("end", prev.get("end"))
            prev["text"] = f"{prev.get('text', '')} {seg.get('text', '')}".strip()
        else:
            seg["role_label"] = role
            merged.append(seg)
    return merged


def build_output_lines(segments: List[Dict[str, object]]) -> List[str]:
    lines: List[str] = []
    for seg in segments:
        ts = format_timestamp(float(seg.get("start", 0)))
        role = seg.get("role_label") or "Спикер"
        text = str(seg.get("text", "")).strip()
        lines.append(f"[{ts}]")
        lines.append(f"{role}:")
        lines.append(text)
        lines.append("")
    return lines


def write_output_file(output_path: Path, lines: List[str]) -> None:
    content = "\n".join(lines) + "\n"
    output_path.write_text(content, encoding="utf-8-sig")
