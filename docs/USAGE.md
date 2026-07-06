# Usage

## GUI режим

Рекомендуемый режим для повседневной работы:

```env
APP_MODE=gui
```

Запуск:

```powershell
Set-Location C:\AIProjects\PsychoSessionTranscriber
.\.venv\Scripts\Activate.ps1
python main.py
```

В окне доступны кнопки:

- `Запустить Telegram-бота`
- `Остановить Telegram-бота`
- `Выбрать файл на ПК`

## Локальная обработка файла

Поддерживаемые форматы:

```text
.webm .m4a .wav .mp3 .ogg .oga .mp4 .mov .mkv
```

Файл можно выбрать в GUI или положить один медиафайл в `input/` и использовать `APP_MODE=local`.

## Telegram-бот

Запуск только Telegram-бота:

```powershell
python telegram_bot.py
```

Бот принимает аудио/видео и возвращает только итоговый `.txt`. Служебные JSON-отчёты сохраняются локально в `output/`, но не отправляются в Telegram.

Ограничение: облачный Telegram Bot API может не скачивать файлы больше примерно 20 MB. Для больших файлов используйте GUI/локальную обработку или локальный `telegram-bot-api` сервер.

## OpenAI API режим

```env
TRANSCRIBE_BACKEND=api
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_TRANSCRIBE_MODEL=gpt-4o-transcribe
POSTPROCESS_LLM_ENABLED=1
OPENAI_POSTPROCESS_MODEL=gpt-4o-mini
```

После обработки рядом с итоговым `.txt` создаётся:

```text
<file>.openai_usage.json
```

В нём видно, какие OpenAI модели использовались, сколько было запросов, сколько секунд/байт аудио отправлено и сколько токенов вернул API.
