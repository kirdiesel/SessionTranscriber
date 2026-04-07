"""Preprocessing, VAD, and segmentation helpers."""

from __future__ import annotations

import logging
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence, Tuple

import numpy as np
import torch

from . import config


@dataclass
class SpeechSegment:
    start: float
    end: float
    file_path: Path | None = None


_SILERO_MODEL = None
_SILERO_GET_TIMESTAMPS = None


def preprocess_audio(input_media: Path, output_wav: Path) -> None:
    filters: List[str] = []
    if config.PREPROCESS_NORMALIZE_AUDIO:
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    if config.PREPROCESS_NOISE_REDUCTION:
        filters.append("afftdn=nf=-25")
    if not filters:
        filters.append("anull")

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_media),
        "-vn",
        "-af",
        ",".join(filters),
        "-acodec",
        config.AUDIO_CODEC,
        "-ar",
        str(config.AUDIO_SAMPLE_RATE),
        "-ac",
        str(config.AUDIO_CHANNELS),
        str(output_wav),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg preprocessing failed: {result.stderr}")


def _read_wav_mono_16k(wav_path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        sample_width = wav_file.getsampwidth()
        nframes = wav_file.getnframes()
        raw = wav_file.readframes(nframes)

    if sample_width != 2:
        raise RuntimeError("Expected PCM16 WAV for VAD.")

    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)

    if sample_rate != 16000:
        raise RuntimeError("VAD expects 16kHz WAV after preprocessing.")
    return audio, sample_rate


def _load_silero():
    global _SILERO_MODEL, _SILERO_GET_TIMESTAMPS
    if _SILERO_MODEL is not None and _SILERO_GET_TIMESTAMPS is not None:
        return _SILERO_MODEL, _SILERO_GET_TIMESTAMPS

    model, utils = torch.hub.load(
        repo_or_dir="snakers4/silero-vad",
        model="silero_vad",
        force_reload=False,
        trust_repo=True,
    )
    get_speech_timestamps = utils[0]
    _SILERO_MODEL = model
    _SILERO_GET_TIMESTAMPS = get_speech_timestamps
    return _SILERO_MODEL, _SILERO_GET_TIMESTAMPS


def _energy_vad(audio: np.ndarray, sample_rate: int) -> List[Tuple[float, float]]:
    frame = max(1, int(sample_rate * (config.VAD_FRAME_MS / 1000.0)))
    if frame <= 0:
        return []
    energies = []
    starts = []
    for i in range(0, len(audio), frame):
        chunk = audio[i : i + frame]
        if len(chunk) == 0:
            continue
        rms = float(np.sqrt(np.mean(np.square(chunk))))
        energies.append(rms)
        starts.append(i / sample_rate)
    if not energies:
        return []
    threshold = max(np.percentile(energies, 40) * 1.15, 0.012)
    segments: List[Tuple[float, float]] = []
    in_speech = False
    seg_start = 0.0
    frame_sec = frame / sample_rate
    for idx, energy in enumerate(energies):
        ts = starts[idx]
        if energy >= threshold and not in_speech:
            seg_start = ts
            in_speech = True
        if energy < threshold and in_speech:
            segments.append((seg_start, ts + frame_sec))
            in_speech = False
    if in_speech:
        segments.append((seg_start, len(audio) / sample_rate))
    return segments


def _merge_by_gap(segments: Sequence[Tuple[float, float]], gap_sec: float) -> List[Tuple[float, float]]:
    if not segments:
        return []
    merged = [list(segments[0])]
    for start, end in segments[1:]:
        if start - merged[-1][1] <= gap_sec:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(float(s), float(e)) for s, e in merged]


def _enforce_segment_lengths(
    segments: Sequence[Tuple[float, float]],
    min_sec: float,
    max_sec: float,
    overlap_ratio: float,
) -> List[Tuple[float, float]]:
    if not segments:
        return []
    prepared: List[Tuple[float, float]] = []
    overlap = max(0.0, min(0.3, overlap_ratio)) * max_sec

    for start, end in segments:
        duration = end - start
        if duration <= 0:
            continue
        if duration <= max_sec:
            prepared.append((start, end))
            continue
        cursor = start
        while cursor < end:
            seg_end = min(end, cursor + max_sec)
            prepared.append((cursor, seg_end))
            if seg_end >= end:
                break
            cursor = max(cursor + max_sec - overlap, cursor + 0.5)

    # Merge very short segments with neighbors to avoid phrase truncation.
    result: List[Tuple[float, float]] = []
    for seg in prepared:
        s, e = seg
        if not result:
            result.append(seg)
            continue
        if (e - s) < min_sec:
            prev_s, prev_e = result[-1]
            result[-1] = (prev_s, max(prev_e, e))
        else:
            result.append(seg)
    return result


def detect_and_segment_speech(wav_path: Path) -> List[SpeechSegment]:
    audio, sr = _read_wav_mono_16k(wav_path)
    speech_ranges: List[Tuple[float, float]]

    if not config.VAD_ENABLED:
        speech_ranges = [(0.0, len(audio) / sr)]
    else:
        try:
            model, get_speech_timestamps = _load_silero()
            raw = get_speech_timestamps(
                torch.from_numpy(audio),
                model,
                sampling_rate=sr,
                threshold=config.VAD_THRESHOLD,
                min_speech_duration_ms=int(config.VAD_MIN_SPEECH_SEC * 1000),
                min_silence_duration_ms=config.VAD_MIN_SILENCE_MS,
                speech_pad_ms=120,
            )
            speech_ranges = [(item["start"] / sr, item["end"] / sr) for item in raw]
        except Exception as exc:  # noqa: BLE001
            logging.warning("Silero VAD failed, fallback to energy VAD: %s", exc)
            speech_ranges = _energy_vad(audio, sr)

    speech_ranges = _merge_by_gap(speech_ranges, config.VAD_MERGE_GAP_SEC)
    speech_ranges = _enforce_segment_lengths(
        speech_ranges,
        min_sec=config.SEGMENT_MIN_SEC,
        max_sec=config.SEGMENT_MAX_SEC,
        overlap_ratio=config.SEGMENT_OVERLAP_RATIO,
    )
    return [SpeechSegment(start=s, end=e) for s, e in speech_ranges if (e - s) > 0.05]


def materialize_segments(wav_path: Path, segments: List[SpeechSegment], target_dir: Path) -> List[SpeechSegment]:
    target_dir.mkdir(parents=True, exist_ok=True)
    out: List[SpeechSegment] = []
    for idx, seg in enumerate(segments, start=1):
        seg_path = target_dir / f"seg_{idx:04d}.wav"
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(wav_path),
            "-ss",
            f"{seg.start:.3f}",
            "-to",
            f"{seg.end:.3f}",
            "-acodec",
            config.AUDIO_CODEC,
            "-ar",
            str(config.AUDIO_SAMPLE_RATE),
            "-ac",
            str(config.AUDIO_CHANNELS),
            str(seg_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg segmentation failed: {result.stderr}")
        out.append(SpeechSegment(start=seg.start, end=seg.end, file_path=seg_path))
    return out
