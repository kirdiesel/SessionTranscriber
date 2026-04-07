"""Transcription backends: local whisper and OpenAI API."""

from __future__ import annotations

import re
import time
import wave
from pathlib import Path
from typing import Dict, List, Optional

import torch
import whisper
from openai import OpenAI

from . import config
from .api_usage import record_audio_transcription


_LOCAL_MODEL = None
_OPENAI_CLIENT = None


def _segment_field(segment: object, field: str):
    if isinstance(segment, dict):
        return segment.get(field)
    return getattr(segment, field, None)


def _coerce_float(value: object) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _chunk_duration_seconds(chunk_path: Path) -> float:
    with wave.open(str(chunk_path), "rb") as wav_file:
        frames = wav_file.getnframes()
        rate = wav_file.getframerate()
    if rate <= 0:
        return 1.0
    return max(1.0, frames / rate)


def _normalize_segments(segments_raw: List[object], offset_seconds: float) -> List[Dict[str, object]]:
    segments: List[Dict[str, object]] = []
    for seg in segments_raw:
        start = _segment_field(seg, "start")
        end = _segment_field(seg, "end")
        text = _segment_field(seg, "text")
        if start is None or end is None:
            continue
        normalized: Dict[str, object] = {
            "start": float(start) + offset_seconds,
            "end": float(end) + offset_seconds,
            "text": str(text or "").strip(),
        }
        for key in ("avg_logprob", "no_speech_prob", "compression_ratio", "confidence"):
            val = _coerce_float(_segment_field(seg, key))
            if val is not None:
                normalized[key] = val
        segments.append(normalized)
    return segments


def _segments_from_text(text: str, offset_seconds: float, duration_seconds: float) -> List[Dict[str, object]]:
    normalized = " ".join(str(text).split()).strip()
    if not normalized:
        return []

    sentence_parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", normalized) if p.strip()]
    if len(sentence_parts) == 1 and len(sentence_parts[0].split()) > 30:
        words = sentence_parts[0].split()
        sentence_parts = []
        while words:
            sentence_parts.append(" ".join(words[:18]))
            words = words[18:]

    if not sentence_parts:
        sentence_parts = [normalized]

    total_weight = sum(max(1, len(part)) for part in sentence_parts)
    t = offset_seconds
    segments: List[Dict[str, object]] = []
    for i, part in enumerate(sentence_parts):
        weight = max(1, len(part))
        span = duration_seconds * (weight / total_weight)
        start = t
        end = (
            offset_seconds + duration_seconds
            if i == len(sentence_parts) - 1
            else min(offset_seconds + duration_seconds, t + span)
        )
        if end <= start:
            end = start + 0.5
        segments.append({"start": start, "end": end, "text": part})
        t = end
    return segments


def _get_local_model():
    global _LOCAL_MODEL
    if _LOCAL_MODEL is None:
        _LOCAL_MODEL = whisper.load_model(config.LOCAL_WHISPER_MODEL)
    return _LOCAL_MODEL


def _get_openai_client() -> OpenAI:
    global _OPENAI_CLIENT
    if _OPENAI_CLIENT is None:
        if not config.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not set for TRANSCRIBE_BACKEND=api.")
        _OPENAI_CLIENT = OpenAI(api_key=config.OPENAI_API_KEY)
    return _OPENAI_CLIENT


def _transcribe_local(chunk_path: Path, offset_seconds: float) -> List[Dict[str, object]]:
    model = _get_local_model()
    language = config.TRANSCRIBE_LANGUAGE or None
    result = model.transcribe(
        str(chunk_path),
        task="transcribe",
        language=language,
        fp16=torch.cuda.is_available(),
        verbose=False,
    )
    return _normalize_segments(result.get("segments", []), offset_seconds)


def _segments_from_words(words_raw: List[object], offset_seconds: float) -> List[Dict[str, object]]:
    segments: List[Dict[str, object]] = []
    current_words: List[str] = []
    seg_start: Optional[float] = None
    seg_end: Optional[float] = None

    for word_obj in words_raw:
        word = str(_segment_field(word_obj, "word") or "").strip()
        w_start = _coerce_float(_segment_field(word_obj, "start"))
        w_end = _coerce_float(_segment_field(word_obj, "end"))
        if not word:
            continue
        if seg_start is None and w_start is not None:
            seg_start = w_start
        if w_end is not None:
            seg_end = w_end
        current_words.append(word)

        boundary = word.endswith((".", "?", "!", "?")) or len(current_words) >= 24
        if boundary and seg_start is not None and seg_end is not None:
            text = " ".join(current_words).strip()
            segments.append(
                {
                    "start": seg_start + offset_seconds,
                    "end": seg_end + offset_seconds,
                    "text": text,
                }
            )
            current_words = []
            seg_start = None
            seg_end = None

    if current_words and seg_start is not None and seg_end is not None:
        segments.append(
            {
                "start": seg_start + offset_seconds,
                "end": seg_end + offset_seconds,
                "text": " ".join(current_words).strip(),
            }
        )
    return segments


def _response_segments(response: object) -> Optional[List[object]]:
    segments_raw = getattr(response, "segments", None)
    if segments_raw is None and isinstance(response, dict):
        segments_raw = response.get("segments")
    if segments_raw:
        return list(segments_raw)
    return None


def _response_words(response: object) -> Optional[List[object]]:
    words_raw = getattr(response, "words", None)
    if words_raw is None and isinstance(response, dict):
        words_raw = response.get("words")
    if words_raw:
        return list(words_raw)
    return None


def _response_text(response: object) -> str:
    if isinstance(response, str):
        return response.strip()
    text_only = getattr(response, "text", None)
    if text_only is None and isinstance(response, dict):
        text_only = response.get("text")
    return str(text_only or "").strip()


def _preferred_response_formats(model_name: str) -> List[str]:
    model = (model_name or "").strip().lower()
    if model == "whisper-1":
        return ["verbose_json", "json", "text"]
    return ["json", "text", "verbose_json"]


def _should_try_next_format(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "response_format" in msg and ("not compatible" in msg or "unsupported_value" in msg)


def _transcribe_api(chunk_path: Path, offset_seconds: float) -> List[Dict[str, object]]:
    client = _get_openai_client()
    duration = _chunk_duration_seconds(chunk_path)
    input_bytes = chunk_path.stat().st_size
    model_name = config.OPENAI_TRANSCRIBE_MODEL
    response_formats = _preferred_response_formats(model_name)
    last_err: Exception | None = None

    for response_format in response_formats:
        try:
            with chunk_path.open("rb") as audio_file:
                response = client.audio.transcriptions.create(
                    file=audio_file,
                    model=model_name,
                    response_format=response_format,
                    language=config.TRANSCRIBE_LANGUAGE or None,
                )
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            record_audio_transcription(
                model=model_name,
                status="error",
                response_format=response_format,
                input_file=chunk_path,
                input_bytes=input_bytes,
                audio_seconds=duration,
                error=exc,
            )
            if _should_try_next_format(exc):
                continue
            raise

        record_audio_transcription(
            model=model_name,
            status="success",
            response_format=response_format,
            input_file=chunk_path,
            input_bytes=input_bytes,
            audio_seconds=duration,
            response=response,
        )

        segments_raw = _response_segments(response)
        if segments_raw:
            return _normalize_segments(segments_raw, offset_seconds)

        words_raw = _response_words(response)
        if words_raw:
            segments = _segments_from_words(words_raw, offset_seconds)
            if segments:
                return segments

        text_only = _response_text(response)
        if text_only:
            segments = _segments_from_text(text_only, offset_seconds, duration)
            if segments:
                return segments

    if last_err is not None:
        raise RuntimeError(f"API transcription failed for all response formats: {last_err}") from last_err

    raise RuntimeError("API returned empty transcription payload for all response formats.")


def transcribe_chunk(chunk_path: Path, offset_seconds: float) -> List[Dict[str, object]]:
    last_err: Exception | None = None
    backoffs = [1, 2, 4]

    for delay in backoffs:
        try:
            if config.TRANSCRIBE_BACKEND == "api":
                return _transcribe_api(chunk_path, offset_seconds)
            if config.TRANSCRIBE_BACKEND == "local":
                return _transcribe_local(chunk_path, offset_seconds)
            raise RuntimeError(
                f"Unknown TRANSCRIBE_BACKEND={config.TRANSCRIBE_BACKEND}. "
                "Allowed values: local/api."
            )
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            time.sleep(delay)

    raise RuntimeError(f"Failed to transcribe {chunk_path}: {last_err}")
