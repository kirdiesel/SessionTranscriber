"""Utility helpers for IO, validation, and process calls."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from . import config

ALLOWED_MEDIA_SUFFIXES = {".webm", ".m4a", ".wav", ".mp3", ".ogg", ".oga", ".mp4", ".mov", ".mkv"}


def ensure_dirs() -> None:
    Path(config.INPUT_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.OUTPUT_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.LOG_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(config.TMP_FOLDER).mkdir(parents=True, exist_ok=True)


def check_ffmpeg_available() -> None:
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("ffmpeg not found in PATH.")


def find_single_input_media(input_dir: str) -> Path:
    paths: List[Path] = [
        p for p in Path(input_dir).iterdir() if p.is_file() and p.suffix.lower() in ALLOWED_MEDIA_SUFFIXES
    ]
    if len(paths) == 0:
        raise RuntimeError("No media file found in input/.")
    if len(paths) > 1:
        raise RuntimeError("Multiple media files found in input/. Keep one file or use file picker.")
    return paths[0]


def pick_input_media_file() -> Optional[Path]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as exc:  # noqa: BLE001
        logging.warning("Tkinter unavailable, cannot open file dialog: %s", exc)
        return None

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    initial_dir = config.FILE_DIALOG_INITIAL_DIR or str(Path.cwd())
    selected = filedialog.askopenfilename(
        title="\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0444\u0430\u0439\u043b \u0434\u043b\u044f \u0442\u0440\u0430\u043d\u0441\u043a\u0440\u0438\u0431\u0430\u0446\u0438\u0438",
        initialdir=initial_dir,
        filetypes=[
            ("Media files", "*.webm *.m4a *.wav *.mp3 *.ogg *.oga *.mp4 *.mov *.mkv"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()

    if not selected:
        return None

    selected_path = Path(selected)
    if selected_path.suffix.lower() not in ALLOWED_MEDIA_SUFFIXES:
        raise RuntimeError(f"Unsupported file extension: {selected_path.suffix}")
    return selected_path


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
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    return float(result.stdout.strip())


def warn(message: str) -> None:
    logging.warning(message)


def extract_audio(input_media: Path, wav_path: Path) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_media),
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
        raise RuntimeError(f"ffmpeg failed: {result.stderr}")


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
        role = seg.get("role_label") or "\u0421\u043f\u0438\u043a\u0435\u0440"
        if not merged:
            seg["role_label"] = role
            merged.append(seg)
            continue

        prev = merged[-1]
        prev_role = prev.get("role_label") or "\u0421\u043f\u0438\u043a\u0435\u0440"
        if prev_role == role:
            prev["end"] = seg.get("end", prev.get("end"))
            prev["text"] = f"{prev.get('text', '')} {seg.get('text', '')}".strip()
        else:
            seg["role_label"] = role
            merged.append(seg)
    return merged


def _display_role(role_label: str | None) -> str:
    if not role_label:
        return "\u0421\u043f\u0438\u043a\u0435\u0440"
    return role_label


def build_output_lines(segments: List[Dict[str, object]]) -> List[str]:
    lines: List[str] = []
    prev_role: str | None = None
    for seg in segments:
        ts = format_timestamp(float(seg.get("start", 0)))
        role = _display_role(seg.get("role_label"))
        text = str(seg.get("text", "")).strip()
        if role != prev_role:
            if lines:
                lines.append("")
            lines.append(f"{role}:")
            prev_role = role
        lines.append(f"{ts} - {text}")
    lines.append("")
    return lines


def write_output_file(output_path: Path, lines: List[str]) -> None:
    content = "\n".join(lines) + "\n"
    output_path.write_text(content, encoding="utf-8")
