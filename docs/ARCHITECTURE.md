# Architecture

## Компоненты

```text
main.py
telegram_bot.py
psycho_transcriber/
  config.py
  gui.py
  main.py
  speech_segments.py
  transcribe.py
  diarize.py
  postprocess.py
  api_usage.py
  pipeline_lock.py
  utils.py
```

## Pipeline

```text
media input
-> ffmpeg preprocessing
-> VAD
-> segmentation
-> ASR
-> diarization
-> role labels
-> semantic post-processing
-> output .txt
-> quality/openai reports
```

## ASR

`psycho_transcriber/transcribe.py` поддерживает два backend:

- `local`: локальный Whisper.
- `api`: OpenAI Audio API.

Для API режима фиксируется usage event в `psycho_transcriber/api_usage.py`.

## Diarization

`psycho_transcriber/diarize.py` использует локальную обработку аудио и clustering. Hugging Face токен не требуется.

После clustering применяется сглаживание коротких переключений спикеров.

## Post-processing

`psycho_transcriber/postprocess.py` отвечает за:

- stitch overlap-стыков;
- suspicious detection;
- обязательные словарные исправления;
- LLM-реконструкцию и LLM-исправление подозрительных сегментов;
- безопасное назначение ролей;
- quality report;
- fallback на исходный transcript при ошибке слоя.

## GUI и Telegram

`psycho_transcriber/gui.py` запускает desktop-окно на `tkinter`.

`telegram_bot.py` работает как отдельный процесс и вызывает тот же `run_pipeline`.

`psycho_transcriber/pipeline_lock.py` защищает общий `logs/tmp` от одновременной записи, если локальная обработка и Telegram-бот запускают pipeline одновременно.

## Output

Основной результат:

```text
output/<file>.txt
```

Служебные артефакты:

```text
output/<file>.postprocess.raw.txt
output/<file>.postprocess.processed.txt
output/<file>.postprocess.diff.txt
output/<file>.postprocess.report.json
output/<file>.openai_usage.json
```
