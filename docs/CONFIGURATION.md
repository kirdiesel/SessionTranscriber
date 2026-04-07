# Configuration

Настройки читаются из `.env` в корне проекта. Не публикуйте `.env` в GitHub.

## Основные параметры

```env
APP_MODE=gui
TRANSCRIBE_BACKEND=api
TRANSCRIBE_LANGUAGE=ru
DIARIZATION_ENABLED=1
```

`APP_MODE`:

- `gui`: окно приложения.
- `local`: локальная обработка файла.
- `bot`: только Telegram-бот.
- `both`: бот в фоне и локальный выбор файла.

`TRANSCRIBE_BACKEND`:

- `api`: OpenAI Audio API.
- `local`: локальный Whisper.

## OpenAI

```env
OPENAI_API_KEY=
OPENAI_TRANSCRIBE_MODEL=gpt-4o-transcribe
OPENAI_POSTPROCESS_MODEL=gpt-4o-mini
POSTPROCESS_LLM_ENABLED=1
```

Если `TRANSCRIBE_BACKEND=api`, `OPENAI_API_KEY` обязателен.

## Локальный Whisper

```env
TRANSCRIBE_BACKEND=local
LOCAL_WHISPER_MODEL=large-v3
```

Локальный режим требует больше CPU/GPU ресурсов и работает медленнее на слабом железе.

## Preprocessing, VAD и segmentation

```env
PREPROCESS_ENABLED=1
PREPROCESS_NOISE_REDUCTION=1
PREPROCESS_NORMALIZE_AUDIO=1
VAD_ENABLED=1
VAD_THRESHOLD=0.6
SEGMENT_MIN_SEC=1.5
SEGMENT_MAX_SEC=10.0
SEGMENT_OVERLAP_RATIO=0.25
```

Цель: нормализовать звук, убрать часть шума, выделить речь и разбить её на короткие сегменты без обрывов.

## Semantic post-processing

```env
POSTPROCESS_ENABLED=1
POSTPROCESS_DICT_ENABLED=1
POSTPROCESS_LLM_ENABLED=1
POSTPROCESS_ROLE_ENABLED=1
POSTPROCESS_STITCH_ENABLED=1
POSTPROCESS_CONTEXT_WINDOW_SEC=45.0
POSTPROCESS_SHORT_SEGMENT_SEC=1.5
POSTPROCESS_COHERENCE_TARGET=0.85
```

Порядок обработки:

```text
ASR -> stitch -> context_merging -> llm_reconstruction -> suspicious_detection -> dict_correction -> suspicious_reprocessing -> role_inference_safe -> export -> quality_report
```

## Telegram

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALLOWED_USER_IDS=
TELEGRAM_BOT_API_BASE_URL=
TELEGRAM_BOT_API_FILE_URL=
```

`TELEGRAM_ALLOWED_USER_IDS` можно оставить пустым, тогда бот принимает файлы от всех пользователей.

Для больших файлов нужен локальный `telegram-bot-api` сервер и заполненные `TELEGRAM_BOT_API_BASE_URL`/`TELEGRAM_BOT_API_FILE_URL`.
