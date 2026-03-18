"""Diarization utilities for Phase 2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
import os

from pyannote.audio import Pipeline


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
