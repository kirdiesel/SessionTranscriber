"""Diarization utilities for Phase 2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
import os

from pyannote.audio import Pipeline

from . import config


@dataclass
class SpeakerSegment:
    start: float
    end: float
    speaker: str


def diarize_audio(wav_path: Path) -> List[SpeakerSegment]:
    hf_token = os.getenv("HUGGINGFACE_TOKEN") or os.getenv("HF_TOKEN") or os.getenv("PYANNOTE_TOKEN")
    if not hf_token:
        raise RuntimeError("Hugging Face token не найден (HUGGINGFACE_TOKEN/HF_TOKEN/PYANNOTE_TOKEN).")

    pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization", use_auth_token=hf_token)
    diarization = pipeline(str(wav_path))

    segments: List[SpeakerSegment] = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        segments.append(SpeakerSegment(start=float(turn.start), end=float(turn.end), speaker=str(speaker)))
    return segments


def _overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> float:
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def align_segments(
    transcript_segments: List[Dict[str, object]],
    speaker_segments: List[SpeakerSegment],
) -> List[Dict[str, object]]:
    aligned = []
    for seg in transcript_segments:
        start = float(seg["start"])
        end = float(seg["end"])
        overlaps = []
        for sp in speaker_segments:
            ov = _overlap(start, end, sp.start, sp.end)
            if ov > 0:
                overlaps.append((ov, sp.speaker))
        overlaps.sort(reverse=True)
        speaker_id: Optional[str] = overlaps[0][1] if overlaps else None
        overlap_flag = len(overlaps) > 1

        aligned.append(
            {
                **seg,
                "speaker_id": speaker_id,
                "overlap": overlap_flag,
            }
        )
    return aligned


def merge_short_segments(
    segments: List[Dict[str, object]], threshold_seconds: float = 0.3
) -> List[Dict[str, object]]:
    if not segments:
        return segments

    merged: List[Dict[str, object]] = []
    for seg in segments:
        start = float(seg["start"])
        end = float(seg["end"])
        duration = end - start
        if duration > threshold_seconds or not merged:
            merged.append(seg)
            continue

        prev = merged[-1]
        prev["end"] = seg["end"]
        prev["text"] = f"{prev['text']} {seg['text']}".strip()
    return merged


def count_questions(text: str) -> int:
    return text.count("?")


def assign_roles(segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
    speaker_ids = sorted({s["speaker_id"] for s in segments if s.get("speaker_id") is not None})
    if not speaker_ids:
        return segments

    if len(speaker_ids) == 2:
        first_chunk_end = config.CHUNK_MINUTES * 60
        questions = {sid: 0 for sid in speaker_ids}
        for seg in segments:
            if float(seg["start"]) > first_chunk_end:
                continue
            sid = seg.get("speaker_id")
            if sid in questions:
                questions[sid] += count_questions(str(seg.get("text", "")))
        max_q = max(questions.values())
        psychologist = next(sid for sid, q in questions.items() if q == max_q)
        for seg in segments:
            sid = seg.get("speaker_id")
            if sid == psychologist:
                seg["role_label"] = "Психолог"
            else:
                seg["role_label"] = "Клиент"
        return segments

    mapping = {sid: f"Спикер {i+1}" for i, sid in enumerate(speaker_ids)}
    for seg in segments:
        sid = seg.get("speaker_id")
        if sid in mapping:
            seg["role_label"] = mapping[sid]
    return segments


def apply_overlap_marker(segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
    for seg in segments:
        if seg.get("overlap"):
            seg["text"] = f"[OVERLAP] {seg['text']}"
    return segments
