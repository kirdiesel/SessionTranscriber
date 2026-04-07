"""Local HF-free diarization using acoustic features + clustering."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import wave

import librosa
import numpy as np
from scipy.signal import resample_poly
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


@dataclass
class SpeakerSegment:
    start: float
    end: float
    speaker: str


def _read_wav_mono_16k(wav_path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        sample_width = wav_file.getsampwidth()
        nframes = wav_file.getnframes()
        raw = wav_file.readframes(nframes)

    if sample_width != 2:
        raise RuntimeError("Поддерживается только PCM16 WAV (s16le).")

    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)

    if sample_rate != 16000:
        audio = resample_poly(audio, 16000, sample_rate).astype(np.float32)
        sample_rate = 16000

    return audio, sample_rate


def _extract_segment(audio: np.ndarray, sr: int, start: float, end: float) -> Optional[np.ndarray]:
    start_idx = max(0, int(start * sr))
    end_idx = min(len(audio), int(end * sr))
    if end_idx <= start_idx:
        return None
    segment = audio[start_idx:end_idx]
    min_len = int(0.25 * sr)
    if len(segment) < min_len:
        pad = min_len - len(segment)
        segment = np.pad(segment, (0, pad))
    return segment


def _segment_features(segment: np.ndarray, sr: int) -> np.ndarray:
    mfcc = librosa.feature.mfcc(y=segment, sr=sr, n_mfcc=20)
    zcr = librosa.feature.zero_crossing_rate(y=segment)
    rms = librosa.feature.rms(y=segment)
    centroid = librosa.feature.spectral_centroid(y=segment, sr=sr)
    rolloff = librosa.feature.spectral_rolloff(y=segment, sr=sr)

    features = np.concatenate(
        [
            mfcc.mean(axis=1),
            mfcc.std(axis=1),
            zcr.mean(axis=1),
            zcr.std(axis=1),
            rms.mean(axis=1),
            rms.std(axis=1),
            centroid.mean(axis=1),
            centroid.std(axis=1),
            rolloff.mean(axis=1),
            rolloff.std(axis=1),
        ]
    )
    return features.astype(np.float32)


def _choose_cluster_count(features: np.ndarray) -> int:
    n = features.shape[0]
    if n < 2:
        return 1
    if n < 6:
        return 2

    best_k = 2
    best_score = -1.0
    max_k = min(4, n - 1)
    for k in range(2, max_k + 1):
        labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(features)
        try:
            score = silhouette_score(features, labels, metric="euclidean")
        except Exception:  # noqa: BLE001
            score = -1.0
        if score > best_score:
            best_score = score
            best_k = k
    return best_k


def diarize_audio(wav_path: Path, transcript_segments: List[Dict[str, object]]) -> List[SpeakerSegment]:
    if not transcript_segments:
        return []

    audio, sr = _read_wav_mono_16k(wav_path)

    feats: List[np.ndarray] = []
    bounds: List[Tuple[float, float]] = []
    for seg in transcript_segments:
        start = float(seg["start"])
        end = float(seg["end"])
        chunk = _extract_segment(audio, sr, start, end)
        if chunk is None:
            continue
        feats.append(_segment_features(chunk, sr))
        bounds.append((start, end))

    if not feats:
        raise RuntimeError("Не удалось построить признаки для диаризации.")

    x = np.vstack(feats)
    x = StandardScaler().fit_transform(x)
    k = _choose_cluster_count(x)
    labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(x)

    speaker_segments: List[SpeakerSegment] = []
    for (start, end), label in zip(bounds, labels):
        speaker_segments.append(SpeakerSegment(start=start, end=end, speaker=f"speaker_{int(label)}"))
    return speaker_segments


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


def smooth_speaker_switches(
    segments: List[Dict[str, object]],
    min_turn_seconds: float = 1.0,
) -> List[Dict[str, object]]:
    if len(segments) < 3:
        return segments

    smoothed = [dict(seg) for seg in segments]
    for i in range(1, len(smoothed) - 1):
        prev_seg = smoothed[i - 1]
        cur_seg = smoothed[i]
        next_seg = smoothed[i + 1]
        prev_spk = prev_seg.get("speaker_id")
        cur_spk = cur_seg.get("speaker_id")
        next_spk = next_seg.get("speaker_id")

        if prev_spk is None or cur_spk is None or next_spk is None:
            continue
        if prev_spk == next_spk and cur_spk != prev_spk:
            duration = float(cur_seg.get("end", 0.0)) - float(cur_seg.get("start", 0.0))
            if duration <= min_turn_seconds:
                cur_seg["speaker_id"] = prev_spk
                cur_seg["overlap"] = True
    return smoothed


def assign_roles(segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
    speaker_ids = sorted({s["speaker_id"] for s in segments if s.get("speaker_id") is not None})
    if not speaker_ids:
        return segments

    if len(speaker_ids) == 2:
        mapping = {
            speaker_ids[0]: "Спикер A",
            speaker_ids[1]: "Спикер B",
        }
        for seg in segments:
            sid = seg.get("speaker_id")
            if sid in mapping:
                seg["role_label"] = mapping[sid]
        return segments

    mapping = {
        sid: f"Спикер {i + 1}"
        for i, sid in enumerate(speaker_ids)
    }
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
