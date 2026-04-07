"""Runtime accounting for OpenAI API usage."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import config


@dataclass
class ApiUsageEvent:
    kind: str
    model: str
    status: str
    endpoint: str
    response_format: Optional[str] = None
    input_file: Optional[str] = None
    input_bytes: int = 0
    audio_seconds: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    error: Optional[str] = None


_EVENTS: List[ApiUsageEvent] = []


def _usage_value(usage: object, key: str) -> int:
    if usage is None:
        return 0
    if isinstance(usage, dict):
        value = usage.get(key, 0)
    else:
        value = getattr(usage, key, 0)
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def record_audio_transcription(
    *,
    model: str,
    status: str,
    response_format: str,
    input_file: Path,
    input_bytes: int,
    audio_seconds: float,
    response: object | None = None,
    error: Exception | None = None,
) -> None:
    usage = getattr(response, "usage", None) if response is not None else None
    _EVENTS.append(
        ApiUsageEvent(
            kind="audio_transcription",
            model=model,
            status=status,
            endpoint="/v1/audio/transcriptions",
            response_format=response_format,
            input_file=str(input_file),
            input_bytes=int(input_bytes),
            audio_seconds=float(audio_seconds),
            prompt_tokens=_usage_value(usage, "prompt_tokens"),
            completion_tokens=_usage_value(usage, "completion_tokens"),
            total_tokens=_usage_value(usage, "total_tokens"),
            error=str(error) if error else None,
        )
    )


def record_chat_completion(
    *,
    model: str,
    status: str,
    response: object | None = None,
    error: Exception | None = None,
) -> None:
    usage = getattr(response, "usage", None) if response is not None else None
    _EVENTS.append(
        ApiUsageEvent(
            kind="chat_completion",
            model=model,
            status=status,
            endpoint="/v1/chat/completions",
            prompt_tokens=_usage_value(usage, "prompt_tokens"),
            completion_tokens=_usage_value(usage, "completion_tokens"),
            total_tokens=_usage_value(usage, "total_tokens"),
            error=str(error) if error else None,
        )
    )


def build_usage_report() -> Dict[str, Any]:
    totals: Dict[str, Any] = {
        "openai_api_key_present": bool(config.OPENAI_API_KEY),
        "transcribe_backend": config.TRANSCRIBE_BACKEND,
        "events_total": len(_EVENTS),
        "requests_success": sum(1 for event in _EVENTS if event.status == "success"),
        "requests_error": sum(1 for event in _EVENTS if event.status == "error"),
        "audio_input_bytes": sum(event.input_bytes for event in _EVENTS),
        "audio_input_seconds": round(sum(event.audio_seconds for event in _EVENTS), 3),
        "prompt_tokens": sum(event.prompt_tokens for event in _EVENTS),
        "completion_tokens": sum(event.completion_tokens for event in _EVENTS),
        "total_tokens": sum(event.total_tokens for event in _EVENTS),
    }

    by_kind = Counter(event.kind for event in _EVENTS)
    by_model = defaultdict(lambda: {"requests": 0, "tokens": 0, "audio_seconds": 0.0, "audio_bytes": 0})
    for event in _EVENTS:
        bucket = by_model[event.model]
        bucket["requests"] += 1
        bucket["tokens"] += event.total_tokens
        bucket["audio_seconds"] += event.audio_seconds
        bucket["audio_bytes"] += event.input_bytes

    models = {
        model: {
            "requests": data["requests"],
            "tokens": data["tokens"],
            "audio_seconds": round(data["audio_seconds"], 3),
            "audio_bytes": data["audio_bytes"],
        }
        for model, data in sorted(by_model.items())
    }

    return {
        "summary": totals,
        "by_kind": dict(by_kind),
        "by_model": models,
        "events": [asdict(event) for event in _EVENTS],
    }


def write_usage_report(output_path: Path) -> Path:
    report_path = output_path.with_name(f"{output_path.stem}.openai_usage.json")
    report_path.write_text(json.dumps(build_usage_report(), ensure_ascii=False, indent=2), encoding="utf-8")
    return report_path


def print_usage_report(report_path: Path | None = None) -> None:
    report = build_usage_report()
    summary = report["summary"]
    print("")
    print("OpenAI API usage report")
    print(f"- backend: {summary['transcribe_backend']}")
    print(f"- api key present: {summary['openai_api_key_present']}")
    print(f"- successful requests: {summary['requests_success']}")
    print(f"- failed requests: {summary['requests_error']}")
    print(f"- audio sent: {summary['audio_input_seconds']} sec, {summary['audio_input_bytes']} bytes")
    print(f"- tokens reported by API: {summary['total_tokens']}")
    for model, data in report["by_model"].items():
        print(
            f"- model {model}: requests={data['requests']}, "
            f"audio_sec={data['audio_seconds']}, tokens={data['tokens']}"
        )
    if report_path is not None:
        print(f"- report file: {report_path}")
