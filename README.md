# PsychoSessionTranscriber

Локальная Python-система для транскрибации аудио и видео психологических сессий с разделением реплик по спикерам, безопасным назначением ролей, semantic post-processing и отчётом по использованию OpenAI API.

## Возможности

- GUI-окно: запуск/остановка Telegram-бота и выбор файла на ПК.
- Локальная обработка файлов: `.webm`, `.m4a`, `.wav`, `.mp3`, `.ogg`, `.oga`, `.mp4`, `.mov`, `.mkv`.
- Telegram-бот: принимает медиафайлы и возвращает итоговый `.txt`.
- ASR backend: локальный Whisper или OpenAI API (`gpt-4o-transcribe`, `whisper-1`).
- Preprocessing: mono 16 kHz, нормализация громкости, шумоподавление через `ffmpeg`.
- VAD и сегментация речи перед транскрибацией.
- Локальная diarization без Hugging Face токена.
- Semantic post-processing: stitch, suspicious detection, словарная коррекция, LLM-коррекция, safe role inference.
- Fallback: при ошибке постобработки исходная транскрибация сохраняется без потерь.
- Артефакты качества: raw/processed/diff/report и отдельный `openai_usage.json`.

## Быстрый старт

```powershell
Set-Location C:\AIProjects\PsychoSessionTranscriber
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
```

Перед запуском установите `ffmpeg` и добавьте его в `PATH`.

Если используется OpenAI API, укажите в `.env`:

```env
TRANSCRIBE_BACKEND=api
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_TRANSCRIBE_MODEL=gpt-4o-transcribe
POSTPROCESS_LLM_ENABLED=1
OPENAI_POSTPROCESS_MODEL=gpt-4o-mini
```

## Режимы запуска

`APP_MODE=gui` открывает окно приложения с кнопками.

```powershell
python main.py
```

`APP_MODE=local` запускает только локальную обработку через выбор файла или папку `input/`.

`APP_MODE=bot` запускает только Telegram-бота.

```powershell
python telegram_bot.py
```

`APP_MODE=both` запускает Telegram-бота в фоне и затем локальный выбор файла. Для обычной работы предпочтительнее `gui`.

## Формат результата

Итоговый файл сохраняется в `output/<file_name>.txt`.

```text
Психолог:
00:00:03 - Здравствуйте. С чем вы сегодня пришли?

Клиент:
00:00:07 - Я сейчас ищу работу и чувствую тревогу.
```

Служебные отчёты остаются локально в `output/`:

- `<file>.postprocess.raw.txt`
- `<file>.postprocess.processed.txt`
- `<file>.postprocess.diff.txt`
- `<file>.postprocess.report.json`
- `<file>.openai_usage.json`

Telegram-бот отправляет только итоговый `.txt`.

## Документация

- [docs/USAGE.md](docs/USAGE.md)
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/TELEGRAM_BOT.md](docs/TELEGRAM_BOT.md)
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)
- [docs/GITHUB_CHECKLIST.md](docs/GITHUB_CHECKLIST.md)
- [SECURITY.md](SECURITY.md)

## Лицензия

Proprietary. См. [LICENSE](LICENSE). Использование, распространение и модификация — только с письменного согласия правообладателя.

## Важно перед публикацией

Не публикуйте `.env`, `output/`, `logs/`, `.venv/`, временные папки и реальные аудио/видео записи. Они исключены через `.gitignore`, но перед push всё равно проверьте `git status --short`.
