"""Semantic transcript post-processing with layered fallbacks."""

from __future__ import annotations

import difflib
import json
import logging
import re
from copy import deepcopy
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

from openai import OpenAI

from . import config
from .api_usage import record_chat_completion
from .utils import build_output_lines

Segment = Dict[str, object]

ROLE_PSYCHOLOGIST = "Психолог"
ROLE_CLIENT = "Клиент"
ROLE_SPEAKER = "Спикер"
ROLE_SPEAKER_A = "Спикер A"
ROLE_SPEAKER_B = "Спикер B"

_DICT_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bв речку\b", flags=re.IGNORECASE), "в личку"),
    (re.compile(r"\bяички\b", flags=re.IGNORECASE), "бот"),
    (re.compile(r"\bсубфибирил(ьн\w*)\b", flags=re.IGNORECASE), r"субфебрил\1"),
    (re.compile(r"\bсубфибрил(ьн\w*)\b", flags=re.IGNORECASE), r"субфебрил\1"),
    (re.compile(r"\bдеситибал(ьн\w*)\b", flags=re.IGNORECASE), r"десятибал\1"),
    (re.compile(r"\bтермоневрос\b", flags=re.IGNORECASE), "термоневроз"),
    (re.compile(r"\bпсихосоматику\b", flags=re.IGNORECASE), "психосоматика"),
]

_PSYCHO_PATTERNS = (
    "скажите",
    "расскажите",
    "как вы",
    "что вы",
    "давайте",
    "уточню",
    "подытожим",
    "вернемся",
    "с чем вы",
)

_CLIENT_PATTERNS = (
    "у меня",
    "я чувствую",
    "мне кажется",
    "я думаю",
    "я хочу",
    "я переживаю",
    "мне сложно",
    "мне тяжело",
)

_BAD_PUNCT_RE = re.compile(r"(,\.|\.,|,,+|;;+|::+|!!{2,}|\?{2,}|…{2,}|\.\.\.+,?)")
_GARBAGE_TOKEN_RE = re.compile(r"(?ui)\b[а-яa-z]{16,}\b")


@dataclass
class EditEvent:
    layer: str
    reason: str
    segment_id: Optional[str]
    start: Optional[float]
    end: Optional[float]
    before: str
    after: str


@dataclass
class RoleRefineResult:
    applied: bool
    confidence: float
    reason: str
    mapping: Dict[str, str]
    changed_segments: int


def _safe_text(seg: Segment) -> str:
    return str(seg.get("text", "")).strip()


def _norm(text: str) -> str:
    text = re.sub(r"[^\w\s]", " ", text.lower(), flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _segment_duration(seg: Segment) -> float:
    start = float(seg.get("start", 0.0))
    end = float(seg.get("end", start))
    return max(0.0, end - start)


def _artifact_paths(output_path: Path) -> Dict[str, Path]:
    base = output_path.with_suffix("")
    return {
        "raw": output_path.with_name(f"{base.name}.postprocess.raw.txt"),
        "processed": output_path.with_name(f"{base.name}.postprocess.processed.txt"),
        "diff": output_path.with_name(f"{base.name}.postprocess.diff.txt"),
        "report": output_path.with_name(f"{base.name}.postprocess.report.json"),
        "changes": output_path.with_name(f"{base.name}.postprocess.changes.jsonl"),
        "suspicious": output_path.with_name(f"{base.name}.postprocess.suspicious.json"),
        "corrections": output_path.with_name(f"{base.name}.postprocess.corrections.jsonl"),
    }


def _save_lines(path: Path, lines: List[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _save_diff(before: List[str], after: List[str], diff_path: Path) -> None:
    if not config.POSTPROCESS_SAVE_DIFF:
        return
    diff_lines = list(difflib.unified_diff(before, after, fromfile="before", tofile="after", lineterm=""))
    diff_path.write_text(("\n".join(diff_lines) + "\n") if diff_lines else "NO_CHANGES\n", encoding="utf-8")


def _save_change_events(path: Path, events: List[EditEvent]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")


def _save_suspicious(path: Path, suspicious: Dict[str, Dict[str, object]]) -> None:
    payload = {"count": len(suspicious), "segments": list(suspicious.values())}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _record_event(
    events: List[EditEvent],
    layer: str,
    reason: str,
    seg: Optional[Segment],
    before: str,
    after: str,
) -> None:
    events.append(
        EditEvent(
            layer=layer,
            reason=reason,
            segment_id=str(seg.get("_pp_id")) if seg else None,
            start=float(seg.get("start")) if seg and seg.get("start") is not None else None,
            end=float(seg.get("end")) if seg and seg.get("end") is not None else None,
            before=before,
            after=after,
        )
    )


def _attach_ids(segments: List[Segment]) -> None:
    for i, seg in enumerate(segments):
        seg["_pp_id"] = str(seg.get("_pp_id") or f"seg_{i:05d}")


def _strip_internal(segments: List[Segment]) -> None:
    for seg in segments:
        seg.pop("_pp_id", None)


def _cleanup_text_artifacts(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = cleaned.replace(",.", ".").replace(".,", ".")
    cleaned = re.sub(r",{2,}", ",", cleaned)
    cleaned = re.sub(r";{2,}", ";", cleaned)
    cleaned = re.sub(r":{2,}", ":", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"([!?]){2,}", r"\1", cleaned)
    cleaned = re.sub(r"\.{4,}", "...", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _is_fragment_end(text: str) -> bool:
    if not text:
        return False
    stripped = text.strip()
    if stripped.endswith("-"):
        return True
    if stripped[-1] in ".?!":
        return False
    words = stripped.split()
    if len(words) <= 2:
        return True
    return len(words[-1]) <= 2


def _looks_continuation(text: str) -> bool:
    if not text:
        return False
    first = text.lstrip()[:1]
    return first.islower()


def _count_pattern_hits(text: str, patterns: Iterable[str]) -> int:
    lower = text.lower()
    return sum(lower.count(pattern) for pattern in patterns)


def _stitch_overlap_and_dedup(segments: List[Segment], events: List[EditEvent]) -> Tuple[List[Segment], int]:
    if not segments:
        return segments, 0

    ordered = sorted(segments, key=lambda s: float(s.get("start", 0.0)))
    stitched: List[Segment] = []
    changes = 0

    for seg in ordered:
        current = dict(seg)
        old_text = _safe_text(current)
        current["text"] = _cleanup_text_artifacts(old_text)
        if current["text"] != old_text:
            _record_event(events, "stitch", "punctuation_cleanup", current, old_text, str(current["text"]))
            changes += 1

        if not _safe_text(current):
            _record_event(events, "stitch", "drop_empty", current, old_text, "")
            changes += 1
            continue

        if stitched:
            prev = stitched[-1]
            prev_text = _safe_text(prev)
            cur_text = _safe_text(current)
            same_speaker = prev.get("speaker_id") == current.get("speaker_id")
            gap = float(current.get("start", 0.0)) - float(prev.get("end", 0.0))
            overlap = max(0.0, float(prev.get("end", 0.0)) - float(current.get("start", 0.0)))

            if gap <= 2.5 or overlap > 0:
                prev_words = prev_text.split()
                cur_words = cur_text.split()
                max_k = min(16, len(prev_words), len(cur_words))
                cut = 0
                for k in range(max_k, 1, -1):
                    tail = _norm(" ".join(prev_words[-k:]))
                    head = _norm(" ".join(cur_words[:k]))
                    if tail and tail == head:
                        cut = k
                        break
                if cut:
                    trimmed = " ".join(cur_words[cut:]).strip()
                    if not trimmed:
                        _record_event(events, "stitch", "drop_full_overlap", current, cur_text, "")
                        changes += 1
                        continue
                    current["text"] = trimmed
                    _record_event(events, "stitch", f"trim_overlap_prefix:{cut}", current, cur_text, trimmed)
                    changes += 1
                    cur_text = trimmed

            prev_norm = _norm(prev_text)
            cur_norm = _norm(cur_text)
            similarity = SequenceMatcher(a=prev_norm, b=cur_norm).ratio() if prev_norm and cur_norm else 0.0
            if gap <= 1.5 and (cur_norm == prev_norm or similarity >= 0.93 or (cur_norm and cur_norm in prev_norm)):
                _record_event(events, "stitch", "drop_duplicate", current, cur_text, "")
                changes += 1
                continue

            if same_speaker and gap <= 1.2 and (_is_fragment_end(prev_text) or _looks_continuation(cur_text)):
                merged = f"{prev_text.rstrip('-').strip()} {cur_text}".strip()
                merged = _cleanup_text_artifacts(merged)
                if merged and merged != prev_text:
                    prev["text"] = merged
                    prev["end"] = max(float(prev.get("end", 0.0)), float(current.get("end", 0.0)))
                    _record_event(events, "stitch", "merge_fragment", current, cur_text, merged)
                    changes += 1
                    continue

        stitched.append(current)

    return stitched, changes


def _build_context_cache(segments: List[Segment], window_sec: float) -> Dict[str, Tuple[str, str]]:
    cache: Dict[str, Tuple[str, str]] = {}
    for idx, seg in enumerate(segments):
        seg_id = str(seg["_pp_id"])
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start))
        prev_parts: List[str] = []
        next_parts: List[str] = []

        j = idx - 1
        while j >= 0:
            prev_seg = segments[j]
            prev_end = float(prev_seg.get("end", 0.0))
            if start - prev_end > window_sec:
                break
            txt = _safe_text(prev_seg)
            if txt:
                prev_parts.append(txt)
            j -= 1

        j = idx + 1
        while j < len(segments):
            next_seg = segments[j]
            next_start = float(next_seg.get("start", 0.0))
            if next_start - end > window_sec:
                break
            txt = _safe_text(next_seg)
            if txt:
                next_parts.append(txt)
            j += 1

        prev_parts.reverse()
        cache[seg_id] = (" ".join(prev_parts).strip(), " ".join(next_parts).strip())
    return cache


def _is_low_confidence(seg: Segment) -> bool:
    confidence = seg.get("confidence")
    if isinstance(confidence, (float, int)) and float(confidence) < config.POSTPROCESS_MIN_CONFIDENCE:
        return True

    avg_logprob = seg.get("avg_logprob")
    if isinstance(avg_logprob, (float, int)) and float(avg_logprob) < config.POSTPROCESS_MIN_AVG_LOGPROB:
        return True

    no_speech_prob = seg.get("no_speech_prob")
    if isinstance(no_speech_prob, (float, int)) and float(no_speech_prob) > config.POSTPROCESS_MAX_NO_SPEECH_PROB:
        return True

    return False


def _is_strange_structure(text: str) -> bool:
    tokens = re.findall(r"(?ui)\b\w+\b", text)
    if not tokens:
        return True
    if len(tokens) == 1 and len(tokens[0]) <= 2:
        return True
    if len(tokens) >= 8:
        short_tokens = sum(1 for t in tokens if len(t) <= 1)
        if short_tokens / len(tokens) > 0.45:
            return True
    punct = sum(1 for ch in text if ch in ".,;:!?")
    if punct > max(3, len(text) // 5):
        return True
    return False


def _role_conflict_reason(seg: Segment, text: str) -> Optional[str]:
    role_label = str(seg.get("role_label") or "").strip().lower()
    if role_label not in {ROLE_PSYCHOLOGIST.lower(), ROLE_CLIENT.lower()}:
        return None

    psycho_hits = _count_pattern_hits(text, _PSYCHO_PATTERNS)
    client_hits = _count_pattern_hits(text, _CLIENT_PATTERNS)
    q_count = text.count("?")
    words = max(1, len(text.split()))
    score = (psycho_hits * 2.2) + (q_count * 1.4) - (client_hits * 2.0) - (max(0, words - 18) * 0.05)
    expected = ROLE_PSYCHOLOGIST if score >= 0 else ROLE_CLIENT
    actual = ROLE_PSYCHOLOGIST if role_label == ROLE_PSYCHOLOGIST.lower() else ROLE_CLIENT
    if expected != actual and abs(score) >= 2.0:
        return f"role_conflict:{actual}->{expected}"
    return None


def _suspicious_reasons(seg: Segment) -> List[str]:
    text = _safe_text(seg)
    reasons: List[str] = []
    lower = text.lower()

    if _is_low_confidence(seg):
        reasons.append("low_confidence")
    if _segment_duration(seg) < config.POSTPROCESS_SHORT_SEGMENT_SEC:
        reasons.append("short_segment")
    if _is_fragment_end(text):
        reasons.append("fragment_end")
    if _looks_continuation(text):
        reasons.append("continuation")
    if re.search(r"(.)\1{4,}", lower):
        reasons.append("char_repetition")
    if _BAD_PUNCT_RE.search(lower):
        reasons.append("punctuation_artifact")
    if _GARBAGE_TOKEN_RE.search(lower):
        reasons.append("garbage_token")
    if any(pattern.search(text) for pattern, _ in _DICT_PATTERNS):
        reasons.append("domain_typo")
    if _is_strange_structure(text):
        reasons.append("strange_structure")

    role_conflict = _role_conflict_reason(seg, text)
    if role_conflict:
        reasons.append(role_conflict)

    return sorted(set(reasons))


def _collect_suspicious(segments: List[Segment]) -> Dict[str, Dict[str, object]]:
    suspicious: Dict[str, Dict[str, object]] = {}
    for seg in segments:
        reasons = _suspicious_reasons(seg)
        if not reasons:
            continue
        seg_id = str(seg["_pp_id"])
        suspicious[seg_id] = {
            "segment_id": seg_id,
            "start": float(seg.get("start", 0.0)),
            "end": float(seg.get("end", 0.0)),
            "speaker_id": seg.get("speaker_id"),
            "role_label": seg.get("role_label"),
            "text": _safe_text(seg),
            "reasons": reasons,
        }
    return suspicious


def _apply_dictionary_corrections(
    segments: List[Segment],
    suspicious_ids: Set[str],
    events: List[EditEvent],
) -> int:
    changes = 0
    for seg in segments:
        seg_id = str(seg.get("_pp_id"))
        if seg_id not in suspicious_ids:
            continue

        old_text = _safe_text(seg)
        new_text = old_text
        for pattern, replacement in _DICT_PATTERNS:
            candidate, n = pattern.subn(replacement, new_text)
            if n:
                _record_event(
                    events,
                    "dict",
                    f"domain_replace:{pattern.pattern}",
                    seg,
                    new_text,
                    candidate,
                )
                new_text = candidate
                changes += n
        new_text = _cleanup_text_artifacts(new_text)
        if new_text != old_text:
            seg["text"] = new_text
    return changes


def _get_openai_client() -> OpenAI:
    if not config.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is required for LLM post-processing.")
    return OpenAI(api_key=config.OPENAI_API_KEY)


def _safe_llm_edit(
    old_text: str,
    new_text: str,
    *,
    min_similarity: float = 0.40,
    min_len_ratio: float = 0.55,
    max_len_ratio: float = 1.8,
) -> bool:
    old_norm = _norm(old_text)
    new_norm = _norm(new_text)
    if not new_norm:
        return False
    if not old_norm:
        return True
    similarity = SequenceMatcher(a=old_norm, b=new_norm).ratio()
    ratio = len(new_norm) / max(1, len(old_norm))
    return similarity >= min_similarity and min_len_ratio <= ratio <= max_len_ratio


def _llm_reconstruct_text(client: OpenAI, role: str, prev_ctx: str, current: str, next_ctx: str) -> str:
    response = client.chat.completions.create(
        model=config.OPENAI_POSTPROCESS_MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "Восстанови текст живой речи для текущего сегмента. "
                    "Не сокращай смысл, объединяй обрывки фраз, исправляй грамматику естественно, "
                    "не добавляй новый смысл, не формализуй, не меняй роль говорящего."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Роль: {role}\n"
                    f"Контекст до: {prev_ctx or '-'}\n"
                    f"Текущий сегмент: {current}\n"
                    f"Контекст после: {next_ctx or '-'}\n"
                    "Верни только исправленный текущий сегмент."
                ),
            },
        ],
    )
    record_chat_completion(model=config.OPENAI_POSTPROCESS_MODEL, status="success", response=response)
    candidate = (response.choices[0].message.content or "").strip()
    return candidate or current


def _llm_fix_suspicious_text(
    client: OpenAI,
    role: str,
    reasons: List[str],
    prev_ctx: str,
    current: str,
    next_ctx: str,
) -> str:
    response = client.chat.completions.create(
        model=config.OPENAI_POSTPROCESS_MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "Исправь только явные ASR-ошибки в текущей реплике. "
                    "Сохрани смысл, стиль, роль, таймкодную привязку. "
                    "Не переписывай реплику полностью."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Роль: {role}\n"
                    f"Причины подозрительности: {', '.join(reasons) if reasons else '-'}\n"
                    f"Контекст до: {prev_ctx or '-'}\n"
                    f"Текущий сегмент: {current}\n"
                    f"Контекст после: {next_ctx or '-'}\n"
                    "Верни только исправленный текущий сегмент."
                ),
            },
        ],
    )
    record_chat_completion(model=config.OPENAI_POSTPROCESS_MODEL, status="success", response=response)
    candidate = (response.choices[0].message.content or "").strip()
    return candidate or current


def _apply_llm_reconstruction(
    segments: List[Segment],
    context_cache: Dict[str, Tuple[str, str]],
    events: List[EditEvent],
) -> Tuple[int, int]:
    if not config.POSTPROCESS_LLM_ENABLED or not config.POSTPROCESS_LLM_RECONSTRUCT_ENABLED:
        return 0, 0
    if not config.OPENAI_API_KEY:
        logging.warning("LLM reconstruction skipped: OPENAI_API_KEY is missing.")
        return 0, 0

    client = _get_openai_client()
    changed = 0
    failed = 0
    candidates: List[Segment] = []

    for seg in segments:
        text = _safe_text(seg)
        if not text:
            continue
        has_problem = (
            _is_fragment_end(text)
            or _looks_continuation(text)
            or _BAD_PUNCT_RE.search(text) is not None
            or _segment_duration(seg) < config.POSTPROCESS_SHORT_SEGMENT_SEC
        )
        if has_problem:
            candidates.append(seg)

    for seg in candidates[: max(0, config.POSTPROCESS_LLM_MAX_RECONSTRUCT)]:
        seg_id = str(seg["_pp_id"])
        role = str(seg.get("role_label") or ROLE_SPEAKER)
        old_text = _safe_text(seg)
        prev_ctx, next_ctx = context_cache.get(seg_id, ("", ""))
        try:
            new_text = _llm_reconstruct_text(client, role, prev_ctx, old_text, next_ctx)
            new_text = _cleanup_text_artifacts(new_text)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            logging.warning("LLM reconstruction failed for %s: %s", seg_id, exc)
            continue

        if not _safe_llm_edit(old_text, new_text, min_similarity=0.35, max_len_ratio=1.9):
            _record_event(events, "llm_reconstruct", "rejected_large_rewrite", seg, old_text, new_text)
            continue

        if new_text != old_text:
            seg["text"] = new_text
            changed += 1
            _record_event(events, "llm_reconstruct", "fragment_reconstruction", seg, old_text, new_text)

    return changed, failed


def _apply_llm_suspicious_reprocessing(
    segments: List[Segment],
    suspicious: Dict[str, Dict[str, object]],
    context_cache: Dict[str, Tuple[str, str]],
    events: List[EditEvent],
) -> Tuple[int, Set[str], int]:
    if not config.POSTPROCESS_LLM_ENABLED:
        return 0, set(), 0
    if not config.OPENAI_API_KEY:
        logging.warning("Suspicious LLM correction skipped: OPENAI_API_KEY is missing.")
        return 0, set(), 0

    client = _get_openai_client()
    changed = 0
    failed = 0
    fixed_ids: Set[str] = set()
    index_by_id = {str(seg["_pp_id"]): seg for seg in segments}
    target_ids = list(suspicious.keys())[: max(0, config.POSTPROCESS_LLM_MAX_REPROCESS)]

    for seg_id in target_ids:
        seg = index_by_id.get(seg_id)
        if seg is None:
            continue
        role = str(seg.get("role_label") or ROLE_SPEAKER)
        old_text = _safe_text(seg)
        reasons = list(suspicious.get(seg_id, {}).get("reasons", []))
        prev_ctx, next_ctx = context_cache.get(seg_id, ("", ""))
        try:
            new_text = _llm_fix_suspicious_text(client, role, reasons, prev_ctx, old_text, next_ctx)
            new_text = _cleanup_text_artifacts(new_text)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            logging.warning("LLM suspicious fix failed for %s: %s", seg_id, exc)
            continue

        if not _safe_llm_edit(old_text, new_text):
            _record_event(events, "llm_reprocess", "rejected_large_rewrite", seg, old_text, new_text)
            continue

        if new_text != old_text:
            seg["text"] = new_text
            changed += 1
            fixed_ids.add(seg_id)
            _record_event(events, "llm_reprocess", "suspicious_fix:" + ",".join(reasons), seg, old_text, new_text)

    return changed, fixed_ids, failed


def _ensure_two_speaker_labels(segments: List[Segment]) -> Dict[str, str]:
    speaker_ids = sorted({str(seg.get("speaker_id")) for seg in segments if seg.get("speaker_id") is not None})
    if len(speaker_ids) != 2:
        return {}
    mapping = {speaker_ids[0]: ROLE_SPEAKER_A, speaker_ids[1]: ROLE_SPEAKER_B}
    for seg in segments:
        sid = str(seg.get("speaker_id")) if seg.get("speaker_id") is not None else None
        if sid in mapping and seg.get("role_label") != mapping[sid]:
            seg["role_label"] = mapping[sid]
    return mapping


def _refine_roles_by_patterns(segments: List[Segment], events: List[EditEvent]) -> RoleRefineResult:
    if not config.POSTPROCESS_ROLE_ENABLED:
        return RoleRefineResult(False, 0.0, "disabled", {}, 0)

    speaker_ids = sorted({str(seg.get("speaker_id")) for seg in segments if seg.get("speaker_id") is not None})
    if len(speaker_ids) != 2:
        return RoleRefineResult(False, 0.0, "not_two_speakers", {}, 0)

    base_mapping = _ensure_two_speaker_labels(segments)
    scores: Dict[str, float] = {sid: 0.0 for sid in speaker_ids}
    signal: Dict[str, float] = {sid: 0.0 for sid in speaker_ids}

    for seg in segments:
        sid = seg.get("speaker_id")
        if sid is None:
            continue
        sid_str = str(sid)
        text = _safe_text(seg)
        if not text:
            continue
        psycho_hits = _count_pattern_hits(text, _PSYCHO_PATTERNS)
        client_hits = _count_pattern_hits(text, _CLIENT_PATTERNS)
        question_hits = text.count("?")
        words = max(1, len(text.split()))
        seg_score = psycho_hits * 2.2 - client_hits * 2.0 + question_hits * 1.4
        if words >= 20:
            seg_score -= 1.2
        elif words <= 8 and question_hits > 0:
            seg_score += 0.6
        scores[sid_str] += seg_score
        signal[sid_str] += abs(seg_score)

    total_signal = sum(signal.values())
    diff = abs(scores[speaker_ids[0]] - scores[speaker_ids[1]])
    normalized_margin = diff / (abs(scores[speaker_ids[0]]) + abs(scores[speaker_ids[1]]) + 1e-6)
    confidence = min(1.0, (total_signal / 10.0) * 0.45 + normalized_margin * 0.55)

    if total_signal < config.POSTPROCESS_ROLE_MIN_SIGNAL:
        return RoleRefineResult(False, round(confidence, 3), "low_signal", base_mapping, 0)
    if confidence < config.POSTPROCESS_ROLE_CONFIDENCE_THRESHOLD:
        return RoleRefineResult(False, round(confidence, 3), "low_confidence", base_mapping, 0)

    psychologist_sid = max(scores.items(), key=lambda item: item[1])[0]
    client_sid = speaker_ids[0] if speaker_ids[1] == psychologist_sid else speaker_ids[1]
    mapping = {psychologist_sid: ROLE_PSYCHOLOGIST, client_sid: ROLE_CLIENT}

    changed = 0
    for seg in segments:
        sid = str(seg.get("speaker_id")) if seg.get("speaker_id") is not None else None
        if sid not in mapping:
            continue
        old_role = str(seg.get("role_label") or "")
        new_role = mapping[sid]
        if old_role != new_role:
            seg["role_label"] = new_role
            changed += 1
            _record_event(events, "role", "pattern_confident_mapping", seg, old_role, new_role)

    return RoleRefineResult(True, round(confidence, 3), "confident", mapping, changed)


def _role_instability_ratio(segments: List[Segment]) -> float:
    buckets: Dict[str, List[str]] = {}
    for seg in segments:
        sid = seg.get("speaker_id")
        role = str(seg.get("role_label") or "")
        if sid is None:
            continue
        buckets.setdefault(str(sid), []).append(role)

    switches = 0
    transitions = 0
    for roles in buckets.values():
        for i in range(1, len(roles)):
            transitions += 1
            if roles[i] != roles[i - 1]:
                switches += 1
    return (switches / transitions) if transitions else 0.0


def _punct_artifact_ratio(segments: List[Segment]) -> float:
    if not segments:
        return 0.0
    bad = sum(1 for seg in segments if _BAD_PUNCT_RE.search(_safe_text(seg)))
    return bad / len(segments)


def _garbage_ratio(segments: List[Segment]) -> float:
    if not segments:
        return 0.0
    bad = 0
    for seg in segments:
        text = _safe_text(seg).lower()
        if _GARBAGE_TOKEN_RE.search(text):
            bad += 1
            continue
        weird_tokens = [tok for tok in re.findall(r"(?ui)\b\w+\b", text) if len(tok) >= 16 and len(set(tok)) <= 4]
        if weird_tokens:
            bad += 1
    return bad / len(segments)


def _duplicate_ratio(segments: List[Segment]) -> float:
    if len(segments) < 2:
        return 0.0
    duplicates = 0
    for i in range(1, len(segments)):
        prev = _norm(_safe_text(segments[i - 1]))
        cur = _norm(_safe_text(segments[i]))
        if prev and cur and SequenceMatcher(a=prev, b=cur).ratio() >= 0.94:
            duplicates += 1
    return duplicates / max(1, len(segments) - 1)


def _domain_error_ratio(segments: List[Segment]) -> float:
    if not segments:
        return 0.0
    bad = 0
    for seg in segments:
        text = _safe_text(seg)
        if any(pattern.search(text) for pattern, _ in _DICT_PATTERNS):
            bad += 1
    return bad / len(segments)


def _fragment_ratio(segments: List[Segment]) -> float:
    if not segments:
        return 0.0
    bad = 0
    for seg in segments:
        text = _safe_text(seg)
        if _segment_duration(seg) < config.POSTPROCESS_SHORT_SEGMENT_SEC or _is_fragment_end(text):
            bad += 1
    return bad / len(segments)


def _quality_report(
    segments: List[Segment],
    suspicious_total: int,
    suspicious_unresolved: int,
    dict_corrections: int,
    llm_corrections: int,
) -> Dict[str, float]:
    suspicious_total = max(0, int(suspicious_total))
    suspicious_unresolved = max(0, int(suspicious_unresolved))
    unresolved_capped = min(suspicious_total, suspicious_unresolved) if suspicious_total else 0
    new_suspicious = max(0, suspicious_unresolved - suspicious_total)

    role_instability = _role_instability_ratio(segments)
    role_consistency = 1.0 - role_instability
    garbage = _garbage_ratio(segments)
    punct = _punct_artifact_ratio(segments)
    duplicate = _duplicate_ratio(segments)
    domain_error = _domain_error_ratio(segments)
    fragment = _fragment_ratio(segments)
    unresolved_ratio = (unresolved_capped / suspicious_total) if suspicious_total else 0.0
    resolved_ratio = 1.0 - unresolved_ratio if suspicious_total else 1.0

    coherence = 1.0
    coherence -= fragment * 0.24
    coherence -= unresolved_ratio * 0.20
    coherence -= duplicate * 0.14
    coherence -= punct * 0.14
    coherence -= garbage * 0.12
    coherence -= role_instability * 0.10
    coherence -= domain_error * 0.06
    coherence = max(0.0, min(1.0, coherence))

    score = coherence * 100.0
    score -= new_suspicious * 0.2
    score = max(0.0, min(100.0, score))

    return {
        "segments": float(max(1, len(segments))),
        "role_instability_ratio": round(role_instability, 4),
        "role_consistency": round(role_consistency, 4),
        "garbage_ratio": round(garbage, 4),
        "punctuation_artifact_ratio": round(punct, 4),
        "duplicate_ratio": round(duplicate, 4),
        "fragment_ratio": round(fragment, 4),
        "domain_error_ratio": round(domain_error, 4),
        "coherence_score": round(coherence, 4),
        "suspicious_total": float(suspicious_total),
        "suspicious_unresolved": float(unresolved_capped),
        "suspicious_new_after_processing": float(new_suspicious),
        "suspicious_resolved_ratio": round(resolved_ratio, 4),
        "suspicious_unresolved_ratio": round(unresolved_ratio, 4),
        "dict_corrections": float(dict_corrections),
        "llm_corrections": float(llm_corrections),
        "quality_score": round(score, 2),
    }


def apply_postprocess_layers(segments: List[Segment], output_path: Path) -> List[Segment]:
    if not config.POSTPROCESS_ENABLED:
        logging.info("Postprocess disabled")
        return segments

    paths = _artifact_paths(output_path)
    original = deepcopy(segments)
    processed = deepcopy(segments)
    _attach_ids(processed)

    original_lines = build_output_lines(original)
    if config.POSTPROCESS_SAVE_RAW:
        _save_lines(paths["raw"], original_lines)
        logging.info("Postprocess[raw]: %s", paths["raw"])

    events: List[EditEvent] = []
    changes = {"stitch": 0, "reconstruct": 0, "dict": 0, "llm": 0, "role": 0}
    llm_failed = 0
    suspicious_initial: Dict[str, Dict[str, object]] = {}

    try:
        logging.info("Postprocess start (%d segments)", len(processed))
        if config.POSTPROCESS_STITCH_ENABLED:
            processed, changes["stitch"] = _stitch_overlap_and_dedup(processed, events)
            logging.info("Postprocess[stitch]: %d", changes["stitch"])

        context_cache = _build_context_cache(processed, config.POSTPROCESS_CONTEXT_WINDOW_SEC)
        logging.info("Postprocess[context]: window=%.1fs", config.POSTPROCESS_CONTEXT_WINDOW_SEC)

        rec_changed, rec_failed = _apply_llm_reconstruction(processed, context_cache, events)
        changes["reconstruct"] = rec_changed
        llm_failed += rec_failed
        logging.info("Postprocess[reconstruct]: %d (failed=%d)", rec_changed, rec_failed)

        suspicious_initial = _collect_suspicious(processed)
        _save_suspicious(paths["suspicious"], suspicious_initial)
        logging.info("Postprocess[suspicious]: %s (%d)", paths["suspicious"], len(suspicious_initial))

        suspicious_ids = set(suspicious_initial.keys())
        changes["dict"] = _apply_dictionary_corrections(processed, suspicious_ids, events)
        logging.info("Postprocess[dict]: %d", changes["dict"])

        context_cache = _build_context_cache(processed, config.POSTPROCESS_CONTEXT_WINDOW_SEC)
        suspicious_after_dict = _collect_suspicious(processed)
        llm_changed, llm_fixed_ids, llm_failed_now = _apply_llm_suspicious_reprocessing(
            processed,
            suspicious_after_dict,
            context_cache,
            events,
        )
        changes["llm"] = llm_changed
        llm_failed += llm_failed_now
        logging.info("Postprocess[llm]: %d (failed=%d)", llm_changed, llm_failed_now)

        role_result = _refine_roles_by_patterns(processed, events)
        changes["role"] = role_result.changed_segments
        logging.info(
            "Postprocess[role]: changed=%d, applied=%s, confidence=%.3f, reason=%s",
            role_result.changed_segments,
            role_result.applied,
            role_result.confidence,
            role_result.reason,
        )

        suspicious_final = _collect_suspicious(processed)
        suspicious_total = len(suspicious_initial)
        suspicious_unresolved = len(suspicious_final)
        unresolved_capped = min(suspicious_total, suspicious_unresolved) if suspicious_total else 0
        suspicious_new = max(0, suspicious_unresolved - suspicious_total)

        before_quality = _quality_report(original, suspicious_total, suspicious_total, 0, 0)
        after_quality = _quality_report(
            processed,
            suspicious_total,
            suspicious_unresolved,
            changes["dict"],
            changes["reconstruct"] + changes["llm"],
        )
        quality_delta = round(after_quality["quality_score"] - before_quality["quality_score"], 2)
        real_improvement = quality_delta > 0.0 and (changes["dict"] + changes["reconstruct"] + changes["llm"] > 0)
        if after_quality["quality_score"] >= 100.0 and not real_improvement:
            after_quality["quality_score"] = 99.0
            quality_delta = round(after_quality["quality_score"] - before_quality["quality_score"], 2)

        _strip_internal(processed)
        processed_lines = build_output_lines(processed)
        if config.POSTPROCESS_SAVE_PROCESSED:
            _save_lines(paths["processed"], processed_lines)
            logging.info("Postprocess[processed]: %s", paths["processed"])
        _save_diff(original_lines, processed_lines, paths["diff"])
        if config.POSTPROCESS_SAVE_DIFF:
            logging.info("Postprocess[diff]: %s", paths["diff"])

        _save_change_events(paths["changes"], events)
        _save_change_events(paths["corrections"], [e for e in events if e.layer in {"dict", "llm_reconstruct", "llm_reprocess"}])
        logging.info("Postprocess[changes]: %s", paths["changes"])
        logging.info("Postprocess[corrections]: %s", paths["corrections"])

        report = {
            "pipeline_order": [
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
            ],
            "changes": changes,
            "llm": {
                "reconstruct_attempted": min(len(processed), config.POSTPROCESS_LLM_MAX_RECONSTRUCT)
                if config.POSTPROCESS_LLM_ENABLED and config.POSTPROCESS_LLM_RECONSTRUCT_ENABLED
                else 0,
                "suspicious_attempted": min(len(suspicious_after_dict), config.POSTPROCESS_LLM_MAX_REPROCESS)
                if config.POSTPROCESS_LLM_ENABLED
                else 0,
                "fixed": len(llm_fixed_ids) + changes["reconstruct"],
                "failed": llm_failed,
            },
            "suspicious": {
                "total": suspicious_total,
                "resolved": max(0, suspicious_total - unresolved_capped),
                "unresolved": unresolved_capped,
                "new_after_processing": suspicious_new,
                "artifact": str(paths["suspicious"]),
            },
            "role_refinement": {
                "applied": role_result.applied,
                "confidence": role_result.confidence,
                "reason": role_result.reason,
                "mapping": role_result.mapping,
            },
            "quality_before": before_quality,
            "quality_after": after_quality,
            "quality_target": config.POSTPROCESS_COHERENCE_TARGET,
            "quality_delta": quality_delta,
            "fallback_used": False,
            "events_count": len(events),
            "artifacts": {
                "raw": str(paths["raw"]),
                "processed": str(paths["processed"]),
                "diff": str(paths["diff"]),
                "changes": str(paths["changes"]),
                "corrections": str(paths["corrections"]),
                "report": str(paths["report"]),
            },
        }

        if config.POSTPROCESS_SAVE_REPORT:
            paths["report"].write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            logging.info("Postprocess[report]: %s", paths["report"])

        logging.info(
            "Postprocess done (%d segments), coherence %.3f -> %.3f",
            len(processed),
            before_quality["coherence_score"],
            after_quality["coherence_score"],
        )
        return processed

    except Exception as exc:  # noqa: BLE001
        logging.error("Postprocess error: %s. Returning original transcript.", exc)
        fallback_lines = build_output_lines(original)
        suspicious_total = len(suspicious_initial)
        before_quality = _quality_report(original, suspicious_total, suspicious_total, 0, 0)

        try:
            if config.POSTPROCESS_SAVE_PROCESSED:
                _save_lines(paths["processed"], fallback_lines)
            _save_diff(original_lines, fallback_lines, paths["diff"])
            _save_change_events(paths["changes"], events)
            _save_change_events(paths["corrections"], [e for e in events if e.layer in {"dict", "llm_reconstruct", "llm_reprocess"}])
            _save_suspicious(paths["suspicious"], suspicious_initial)

            if config.POSTPROCESS_SAVE_REPORT:
                fallback_report = {
                    "pipeline_order": [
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
                    ],
                    "changes": changes,
                    "llm": {"reconstruct_attempted": 0, "suspicious_attempted": 0, "fixed": 0, "failed": llm_failed},
                    "suspicious": {
                        "total": suspicious_total,
                        "resolved": 0,
                        "unresolved": suspicious_total,
                        "new_after_processing": 0,
                        "artifact": str(paths["suspicious"]),
                    },
                    "role_refinement": {
                        "applied": False,
                        "confidence": 0.0,
                        "reason": "fallback",
                        "mapping": {},
                    },
                    "quality_before": before_quality,
                    "quality_after": before_quality,
                    "quality_target": config.POSTPROCESS_COHERENCE_TARGET,
                    "quality_delta": 0.0,
                    "fallback_used": True,
                    "error": str(exc),
                    "events_count": len(events),
                }
                paths["report"].write_text(json.dumps(fallback_report, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as artifact_exc:  # noqa: BLE001
            logging.error("Fallback artifact write error: %s", artifact_exc)

        return original
