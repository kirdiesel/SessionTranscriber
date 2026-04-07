"""Main pipeline entrypoint."""

from __future__ import annotations

import logging
import subprocess
import sys
import shutil
from pathlib import Path
from typing import Callable, TypeVar

from tqdm import tqdm

from . import config
from .api_usage import print_usage_report, write_usage_report
from .diarize import (
    align_segments,
    apply_overlap_marker,
    assign_roles,
    diarize_audio,
    merge_short_segments,
    smooth_speaker_switches,
)
from .postprocess import apply_postprocess_layers
from .pipeline_lock import pipeline_lock
from .speech_segments import detect_and_segment_speech, materialize_segments, preprocess_audio
from .transcribe import transcribe_chunk
from .utils import (
    build_output_lines,
    check_ffmpeg_available,
    ensure_dirs,
    file_size_bytes,
    find_single_input_media,
    get_media_duration_seconds,
    pick_input_media_file,
    warn,
    write_output_file,
)

T = TypeVar("T")


def setup_logging() -> None:
    ensure_dirs()
    log_path = Path(config.LOG_FOLDER) / "transcriber.log"
    logging.basicConfig(
        filename=str(log_path),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    duplicates = config.find_duplicate_env_keys()
    if duplicates:
        logging.warning("Duplicate keys in .env: %s", duplicates)


def _cleanup_tmp() -> None:
    tmp_path = Path(config.TMP_FOLDER)
    if not tmp_path.exists():
        return
    for item in tmp_path.glob("*"):
        if item.is_file():
            item.unlink(missing_ok=True)
        else:
            shutil.rmtree(item, ignore_errors=True)


def _run_step(desc: str, enabled: bool, fn: Callable[[], T]) -> T:
    if not enabled:
        return fn()
    with tqdm(total=1, desc=desc) as pbar:
        result = fn()
        pbar.update(1)
    return result


def run_pipeline(input_path: Path, output_path: Path | None = None, show_progress: bool = True) -> Path:
    with pipeline_lock():
        return _run_pipeline_locked(input_path, output_path, show_progress)


def _run_pipeline_locked(input_path: Path, output_path: Path | None = None, show_progress: bool = True) -> Path:
    logging.info("Pipeline start for file: %s", input_path)
    logging.info(
        "Effective ASR backend=%s, api_model=%s, local_model=%s, postprocess_llm=%s",
        config.TRANSCRIBE_BACKEND,
        config.OPENAI_TRANSCRIBE_MODEL,
        config.LOCAL_WHISPER_MODEL,
        int(config.POSTPROCESS_LLM_ENABLED),
    )

    if config.TRANSCRIBE_BACKEND == "api" and not config.OPENAI_API_KEY:
        duplicates = config.find_duplicate_env_keys()
        hint = ""
        if "OPENAI_API_KEY" in duplicates:
            hint = " Duplicate OPENAI_API_KEY entries were found in .env; the last one may be empty."
        raise RuntimeError(f"OPENAI_API_KEY is required for TRANSCRIBE_BACKEND=api.{hint}")

    if not input_path.exists() or not input_path.is_file():
        raise RuntimeError(f"Input file not found: {input_path}")

    check_ffmpeg_available()
    ensure_dirs()

    size = file_size_bytes(input_path)
    if size > config.MAX_FILE_SIZE_BYTES:
        warn("Input file is larger than 1 GB; processing continues.")

    duration_sec = get_media_duration_seconds(input_path)
    if duration_sec / 60.0 > config.MAX_DURATION_MINUTES:
        warn("Input file duration is larger than 90 minutes; processing continues.")

    _cleanup_tmp()

    wav_path = Path(config.TMP_FOLDER) / f"{input_path.stem}.preprocessed.wav"
    if config.PREPROCESS_ENABLED:
        _run_step("preprocessing", show_progress, lambda: preprocess_audio(input_path, wav_path))
    else:
        _run_step("extraction", show_progress, lambda: preprocess_audio(input_path, wav_path))
    logging.info("Preprocessed audio: %s", wav_path)

    speech_segments = _run_step("vad", show_progress, lambda: detect_and_segment_speech(wav_path))
    if not speech_segments:
        raise RuntimeError("No speech detected in audio.")
    logging.info("Speech segments (VAD): %d", len(speech_segments))

    materialized = _run_step(
        "segmentation",
        show_progress,
        lambda: materialize_segments(wav_path, speech_segments, Path(config.TMP_FOLDER) / "segments"),
    )
    logging.info("Materialized segments: %d", len(materialized))

    merged_segments = []
    if show_progress:
        with tqdm(total=len(materialized), desc="asr") as pbar:
            for seg in materialized:
                if seg.file_path is None:
                    continue
                segments = transcribe_chunk(seg.file_path, seg.start)
                merged_segments.extend(segments)
                pbar.update(1)
    else:
        for seg in materialized:
            if seg.file_path is None:
                continue
            segments = transcribe_chunk(seg.file_path, seg.start)
            merged_segments.extend(segments)

    merged_segments.sort(key=lambda s: s["start"])
    logging.info("Transcribed segments: %d", len(merged_segments))

    def _run_diarization() -> None:
        nonlocal merged_segments
        if not config.DIARIZATION_ENABLED:
            logging.info("Diarization is disabled")
            return
        try:
            speaker_segments = diarize_audio(wav_path, merged_segments)
            merged_segments = align_segments(merged_segments, speaker_segments)
            merged_segments = merge_short_segments(merged_segments, threshold_seconds=0.3)
            merged_segments = smooth_speaker_switches(merged_segments, min_turn_seconds=1.0)
            merged_segments = assign_roles(merged_segments)
            merged_segments = apply_overlap_marker(merged_segments)
        except Exception as exc:  # noqa: BLE001
            logging.error("Diarization error: %s", exc)

    _run_step("diarization", show_progress, _run_diarization)

    if output_path is None:
        output_path = Path(config.OUTPUT_FOLDER) / f"{input_path.stem}.txt"

    def _run_postprocess() -> None:
        nonlocal merged_segments
        merged_segments = apply_postprocess_layers(merged_segments, output_path)

    _run_step("postprocess", show_progress, _run_postprocess)

    output_lines = build_output_lines(merged_segments)
    _run_step("save", show_progress, lambda: write_output_file(output_path, output_lines))
    logging.info("Result saved: %s", output_path)

    usage_report_path = write_usage_report(output_path)
    logging.info("OpenAI API usage report saved: %s", usage_report_path)
    print_usage_report(usage_report_path)

    _cleanup_tmp()
    return output_path


def _start_telegram_bot_process() -> subprocess.Popen[str] | None:
    if not config.TELEGRAM_BOT_TOKEN:
        logging.warning("Telegram autostart skipped: TELEGRAM_BOT_TOKEN is not set")
        print("Telegram bot skipped: TELEGRAM_BOT_TOKEN is not set in .env")
        return None

    bot_script = config.BASE_DIR / "telegram_bot.py"
    process = subprocess.Popen(
        [sys.executable, str(bot_script)],
        cwd=str(config.BASE_DIR),
        text=True,
    )
    logging.info("Telegram bot process started: pid=%s", process.pid)
    print(f"Telegram bot started in background, pid={process.pid}")
    return process


def main() -> None:
    setup_logging()
    logging.info("Transcriber startup")

    app_mode = config.APP_MODE
    if config.TELEGRAM_AUTOSTART and app_mode == "local":
        app_mode = "both"

    bot_process = None
    if app_mode in {"gui", "window", "desktop"}:
        from .gui import run_gui

        run_gui()
        return
    if app_mode in {"bot", "telegram"}:
        import telegram_bot

        telegram_bot.main()
        return
    if app_mode == "both":
        bot_process = _start_telegram_bot_process()

    if config.FILE_DIALOG_ENABLED:
        input_path = pick_input_media_file()
        if input_path is None:
            # fallback to input/ behavior if user closed dialog
            input_path = find_single_input_media(config.INPUT_FOLDER)
    else:
        input_path = find_single_input_media(config.INPUT_FOLDER)
    run_pipeline(input_path=input_path, output_path=None, show_progress=True)

    if bot_process is not None:
        print("Local file processing finished. Telegram bot continues in the background.")


if __name__ == "__main__":
    main()
