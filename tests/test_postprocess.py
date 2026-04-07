from __future__ import annotations

import json
from pathlib import Path

from psycho_transcriber import config
from psycho_transcriber.postprocess import (
    ROLE_CLIENT,
    ROLE_PSYCHOLOGIST,
    ROLE_SPEAKER_A,
    ROLE_SPEAKER_B,
    apply_postprocess_layers,
)


def _set_base_config(monkeypatch) -> None:
    monkeypatch.setattr(config, "POSTPROCESS_ENABLED", True)
    monkeypatch.setattr(config, "POSTPROCESS_LLM_ENABLED", False)
    monkeypatch.setattr(config, "POSTPROCESS_LLM_RECONSTRUCT_ENABLED", False)
    monkeypatch.setattr(config, "POSTPROCESS_ROLE_ENABLED", True)
    monkeypatch.setattr(config, "POSTPROCESS_STITCH_ENABLED", True)
    monkeypatch.setattr(config, "POSTPROCESS_SAVE_DIFF", True)
    monkeypatch.setattr(config, "POSTPROCESS_SAVE_RAW", True)
    monkeypatch.setattr(config, "POSTPROCESS_SAVE_PROCESSED", True)
    monkeypatch.setattr(config, "POSTPROCESS_SAVE_REPORT", True)
    monkeypatch.setattr(config, "POSTPROCESS_MAX_LLM_SEGMENTS", 10)
    monkeypatch.setattr(config, "POSTPROCESS_LLM_MAX_RECONSTRUCT", 10)
    monkeypatch.setattr(config, "POSTPROCESS_LLM_MAX_REPROCESS", 10)
    monkeypatch.setattr(config, "POSTPROCESS_MIN_CONFIDENCE", 0.45)
    monkeypatch.setattr(config, "POSTPROCESS_MAX_NO_SPEECH_PROB", 0.7)
    monkeypatch.setattr(config, "POSTPROCESS_MIN_AVG_LOGPROB", -1.2)
    monkeypatch.setattr(config, "POSTPROCESS_ROLE_CONFIDENCE_THRESHOLD", 0.68)
    monkeypatch.setattr(config, "POSTPROCESS_ROLE_MIN_SIGNAL", 2.0)
    monkeypatch.setattr(config, "POSTPROCESS_CONTEXT_WINDOW_SEC", 45.0)
    monkeypatch.setattr(config, "POSTPROCESS_SHORT_SEGMENT_SEC", 1.5)
    monkeypatch.setattr(config, "POSTPROCESS_COHERENCE_TARGET", 0.85)


def _load_report(output_path: Path) -> dict:
    report_path = output_path.with_name(f"{output_path.stem}.postprocess.report.json")
    return json.loads(report_path.read_text(encoding="utf-8"))


def _load_suspicious(output_path: Path) -> dict:
    suspicious_path = output_path.with_name(f"{output_path.stem}.postprocess.suspicious.json")
    return json.loads(suspicious_path.read_text(encoding="utf-8"))


def test_low_confidence_keeps_speaker_ab(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    monkeypatch.setattr(config, "POSTPROCESS_ROLE_CONFIDENCE_THRESHOLD", 0.95)
    monkeypatch.setattr(config, "POSTPROCESS_ROLE_MIN_SIGNAL", 4.0)

    segments = [
        {"start": 0.0, "end": 2.0, "text": "Хорошо, продолжаем.", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A},
        {"start": 2.1, "end": 4.0, "text": "Да, я понимаю.", "speaker_id": "speaker_1", "role_label": ROLE_SPEAKER_B},
        {"start": 4.1, "end": 6.0, "text": "Давайте дальше.", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A},
        {"start": 6.1, "end": 8.0, "text": "Мне сложно.", "speaker_id": "speaker_1", "role_label": ROLE_SPEAKER_B},
    ]

    output_path = tmp_path / "sample.txt"
    processed = apply_postprocess_layers(segments, output_path)
    roles = {seg["role_label"] for seg in processed}

    assert ROLE_PSYCHOLOGIST not in roles
    assert ROLE_CLIENT not in roles
    assert {ROLE_SPEAKER_A, ROLE_SPEAKER_B} <= roles

    report = _load_report(output_path)
    assert report["role_refinement"]["applied"] is False
    assert report["role_refinement"]["reason"] in {"low_confidence", "low_signal"}


def test_dictionary_correction_is_mandatory(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    # Даже если флаг отключен, словарь остается обязательным слоем.
    monkeypatch.setattr(config, "POSTPROCESS_DICT_ENABLED", False)

    segments = [
        {
            "start": 0.0,
            "end": 0.9,
            "text": "У меня субфибирильная температура и это пугает.",
            "speaker_id": "speaker_1",
            "role_label": ROLE_SPEAKER_B,
            "confidence": 0.3,
        }
    ]
    output_path = tmp_path / "sample.txt"
    processed = apply_postprocess_layers(segments, output_path)

    assert "субфебрильная" in processed[0]["text"].lower()
    report = _load_report(output_path)
    assert report["changes"]["dict"] > 0
    assert report["quality_after"]["domain_error_ratio"] < report["quality_before"]["domain_error_ratio"]


def test_stitch_cleans_overlap_without_forced_dot(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    segments = [
        {"start": 0.0, "end": 2.0, "text": "Мы обсудим это", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A},
        {"start": 1.9, "end": 3.5, "text": "обсудим это завтра", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A},
    ]
    output_path = tmp_path / "sample.txt"

    processed = apply_postprocess_layers(segments, output_path)
    all_text = " ".join(seg["text"] for seg in processed)
    assert "обсудим это обсудим это" not in all_text.lower()
    assert "завтра" in all_text.lower()
    assert not all_text.strip().endswith(".,")

    report = _load_report(output_path)
    assert report["quality_after"]["punctuation_artifact_ratio"] <= report["quality_before"]["punctuation_artifact_ratio"]


def test_quality_has_fragment_and_coherence(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    segments = [
        {"start": 0.0, "end": 0.5, "text": "эээ", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A, "confidence": 0.2},
        {"start": 0.6, "end": 1.0, "text": "и.", "speaker_id": "speaker_1", "role_label": ROLE_SPEAKER_B, "confidence": 0.2},
    ]
    output_path = tmp_path / "sample.txt"
    _ = apply_postprocess_layers(segments, output_path)
    report = _load_report(output_path)
    suspicious = _load_suspicious(output_path)

    assert report["quality_after"]["quality_score"] < 100
    assert report["quality_after"]["fragment_ratio"] > 0
    assert 0 <= report["quality_after"]["coherence_score"] <= 1
    assert suspicious["count"] >= 1


def test_pipeline_order_contains_new_stages(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    segments = [
        {"start": 0.0, "end": 2.0, "text": "Скажите, что вас тревожит?", "speaker_id": "speaker_0", "role_label": ROLE_SPEAKER_A},
        {"start": 2.2, "end": 4.0, "text": "Мне тревожно.", "speaker_id": "speaker_1", "role_label": ROLE_SPEAKER_B},
    ]
    output_path = tmp_path / "sample.txt"
    _ = apply_postprocess_layers(segments, output_path)
    report = _load_report(output_path)

    assert report["pipeline_order"] == [
        "asr",
        "stitch",
        "context_merging",
        "llm_reconstruction",
        "suspicious_detection",
        "dict_correction",
        "suspicious_reprocessing",
        "role_inference_safe",
        "export",
        "quality_report",
    ]


def test_acceptance_no_mass_role_inversion(monkeypatch, tmp_path: Path) -> None:
    _set_base_config(monkeypatch)
    segments = [
        {
            "start": 0.0,
            "end": 2.0,
            "text": "Скажите, что вы сейчас чувствуете?",
            "speaker_id": "speaker_0",
            "role_label": ROLE_SPEAKER_A,
        },
        {
            "start": 2.2,
            "end": 4.0,
            "text": "Мне тревожно, я переживаю.",
            "speaker_id": "speaker_1",
            "role_label": ROLE_SPEAKER_B,
        },
        {
            "start": 4.2,
            "end": 6.0,
            "text": "Давайте уточню, когда это началось?",
            "speaker_id": "speaker_0",
            "role_label": ROLE_SPEAKER_A,
        },
        {
            "start": 6.2,
            "end": 8.0,
            "text": "У меня это последние две недели.",
            "speaker_id": "speaker_1",
            "role_label": ROLE_SPEAKER_B,
        },
    ]
    output_path = tmp_path / "sample.txt"
    processed = apply_postprocess_layers(segments, output_path)
    roles = {seg["role_label"] for seg in processed}

    assert roles == {ROLE_PSYCHOLOGIST, ROLE_CLIENT}
    psychologist_lines = [seg for seg in processed if seg["role_label"] == ROLE_PSYCHOLOGIST]
    client_lines = [seg for seg in processed if seg["role_label"] == ROLE_CLIENT]
    assert len(psychologist_lines) == 2
    assert len(client_lines) == 2
