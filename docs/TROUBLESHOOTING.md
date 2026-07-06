# Troubleshooting

## `OPENAI_API_KEY is required for TRANSCRIBE_BACKEND=api`

Проверьте `.env`:

```env
TRANSCRIBE_BACKEND=api
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
```

Также проверьте, что `OPENAI_API_KEY` не указан дважды. Если ниже в `.env` есть пустой `OPENAI_API_KEY=`, он может затереть заполненный ключ.

## OpenAI API возвращает `401 invalid_api_key`

Ключ неверный, отозван или скопирован с лишними символами. Создайте новый ключ в OpenAI dashboard и обновите `.env`.

## OpenAI API возвращает `403 unsupported_country_region_territory`

API-запросы блокируются по региону/доступности. Код корректен, но OpenAI API недоступен из текущей сетевой среды.

## Telegram: `File is too big`

Это ограничение облачного Telegram Bot API. Используйте локальную загрузку через GUI или настройте локальный `telegram-bot-api` сервер.

## `ffmpeg not found in PATH`

Установите `ffmpeg` и добавьте папку с `ffmpeg.exe` в системный `PATH`.

Проверка:

```powershell
ffmpeg -version
ffprobe -version
```

## GUI не открылось

Проверьте, что Python установлен с `tkinter`. В стандартной Windows-установке Python `tkinter` обычно уже есть.

Проверка:

```powershell
python -m tkinter
```

## Бот не стартует из GUI

Проверьте `.env`:

```env
TELEGRAM_BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN
```

Также убедитесь, что не запущен другой процесс `telegram_bot.py` с тем же токеном.

## Обработка зависла на lock

Pipeline использует lock, чтобы локальная обработка и Telegram-бот не писали одновременно в `logs/tmp`.

Если предыдущий процесс был аварийно остановлен, завершите зависшие процессы Python:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like '*PsychoSessionTranscriber*' } |
  Select-Object ProcessId,CommandLine
```

Останавливайте только те процессы, которые точно относятся к этому проекту.
