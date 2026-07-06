# Telegram Bot

## Настройка

В `.env`:

```env
TELEGRAM_BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN
TELEGRAM_ALLOWED_USER_IDS=
```

Если `TELEGRAM_ALLOWED_USER_IDS` пустой, бот доступен всем, кто знает его username. Для приватного использования укажите Telegram user IDs через запятую.

## Запуск из GUI

```env
APP_MODE=gui
```

Запустите:

```powershell
python main.py
```

В окне нажмите `Запустить Telegram-бота`.

## Запуск только бота

```powershell
python telegram_bot.py
```

или:

```env
APP_MODE=bot
```

```powershell
python main.py
```

## Что бот отправляет пользователю

Бот отправляет только итоговый файл:

```text
tg_<chat_id>_<message_id>.txt
```

Служебные отчёты `postprocess.report.json` и `openai_usage.json` не отправляются в Telegram и остаются локально в `output/`.

## Лимиты Telegram

Облачный Telegram Bot API может вернуть `File is too big` для файлов больше примерно 20 MB.

Варианты:

- отправить файл меньше 20 MB;
- использовать GUI и выбрать файл локально;
- поднять локальный `telegram-bot-api` сервер и указать `TELEGRAM_BOT_API_BASE_URL`/`TELEGRAM_BOT_API_FILE_URL`.
