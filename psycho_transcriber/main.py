"""Main pipeline entrypoint."""

from __future__ import annotations

import logging
from pathlib import Path

from . import config
from .chunker import split_audio
from .diarize import (
    align_segments,
    apply_overlap_marker,
    assign_roles,
    diarize_audio,
    merge_short_segments,
)
from .transcribe import transcribe_chunk
from .utils import (
    check_api_key,
    check_ffmpeg_available,
    ensure_dirs,
    extract_audio,
    file_size_bytes,
    find_single_webm,
    get_media_duration_seconds,
    warn,
)


def setup_logging() -> None:
    ensure_dirs()
    log_path = Path(config.LOG_FOLDER) / "transcriber.log"
    logging.basicConfig(
        filename=str(log_path),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )


def main() -> None:
    setup_logging()
    logging.info("Запуск транскрибатора")

    try:
        check_ffmpeg_available()
        check_api_key()
        input_path = find_single_webm(config.INPUT_FOLDER)
        logging.info("Найден файл: %s", input_path)

        size = file_size_bytes(input_path)
        if size > config.MAX_FILE_SIZE_BYTES:
            warn("Файл больше 1GB — продолжаю по настройкам.")

        duration_sec = get_media_duration_seconds(input_path)
        if duration_sec / 60.0 > config.MAX_DURATION_MINUTES:
            warn("Длительность больше 90 минут — продолжаю по настройкам.")

        wav_path = Path(config.TMP_FOLDER) / "audio.wav"
        extract_audio(input_path, wav_path)
        logging.info("Аудио извлечено: %s", wav_path)

        chunk_paths = split_audio(wav_path)
        logging.info("Чанки: %d", len(chunk_paths))

        merged_segments = []
        chunk_len_sec = config.CHUNK_MINUTES * 60
        for idx, chunk_path in enumerate(chunk_paths):
            offset = idx * chunk_len_sec
            segments = transcribe_chunk(chunk_path, offset)
            merged_segments.extend(segments)

        merged_segments.sort(key=lambda s: s["start"])
        logging.info("Сегментов: %d", len(merged_segments))

        try:
            speaker_segments = diarize_audio(wav_path)
            merged_segments = align_segments(merged_segments, speaker_segments)
            merged_segments = merge_short_segments(merged_segments, threshold_seconds=0.3)
            merged_segments = assign_roles(merged_segments)
            merged_segments = apply_overlap_marker(merged_segments)
        except Exception as exc:  # noqa: BLE001
            logging.error("Ошибка диаризации: %s", exc)
            # continue without roles

        # Вывод в файл будет добавлен в фазе 3.

    except Exception as exc:  # noqa: BLE001
        logging.error("Ошибка: %s", exc)
        raise


if __name__ == "__main__":
    main()
