"""Telegram bot entrypoint for PsychoSessionTranscriber."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from psycho_transcriber import config
from psycho_transcriber.main import run_pipeline, setup_logging
from psycho_transcriber.utils import ensure_dirs


SUPPORTED_EXTENSIONS = {
    ".webm",
    ".m4a",
    ".wav",
    ".mp3",
    ".ogg",
    ".oga",
    ".mp4",
    ".mov",
}

PROCESS_LOCK = asyncio.Lock()
TELEGRAM_CLOUD_DOWNLOAD_LIMIT_BYTES = 20 * 1024 * 1024


def _allowed_user(update: Update) -> bool:
    if not config.TELEGRAM_ALLOWED_USER_IDS:
        return True
    user = update.effective_user
    if user is None:
        return False
    return user.id in config.TELEGRAM_ALLOWED_USER_IDS


def _extract_media_info(update: Update) -> tuple[Optional[str], Optional[str], Optional[int]]:
    msg = update.effective_message
    if msg is None:
        return None, None, None

    if msg.document:
        name = msg.document.file_name or f"{msg.document.file_id}.bin"
        return msg.document.file_id, name, msg.document.file_size
    if msg.audio:
        name = msg.audio.file_name or f"{msg.audio.file_id}.m4a"
        return msg.audio.file_id, name, msg.audio.file_size
    if msg.video:
        name = msg.video.file_name or f"{msg.video.file_id}.mp4"
        return msg.video.file_id, name, msg.video.file_size
    if msg.voice:
        return msg.voice.file_id, f"{msg.voice.file_id}.ogg", msg.voice.file_size

    return None, None, None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _ = context
    if update.effective_message is None:
        return
    await update.effective_message.reply_text(
        "Отправьте аудио/видео файл (.webm, .m4a и др.). "
        "В ответ получите .txt с транскрибацией."
    )


async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message is None:
        return

    if not _allowed_user(update):
        await update.effective_message.reply_text("Доступ запрещен.")
        return

    file_id, file_name, file_size = _extract_media_info(update)
    if not file_id or not file_name:
        await update.effective_message.reply_text("Не вижу файла. Отправьте документ/аудио/видео.")
        return

    ext = Path(file_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        await update.effective_message.reply_text(
            "Неподдерживаемый формат. Используйте .webm/.m4a/.wav/.mp3/.ogg/.mp4/.mov."
        )
        return

    if file_size and file_size > config.MAX_FILE_SIZE_BYTES:
        await update.effective_message.reply_text("Файл больше 1 GB. Уменьшите размер.")
        return
    if file_size and file_size > TELEGRAM_CLOUD_DOWNLOAD_LIMIT_BYTES and not config.TELEGRAM_BOT_API_BASE_URL:
        await update.effective_message.reply_text(
            "Файл слишком большой для скачивания через облачный Telegram Bot API "
            "(обычно лимит ~20MB).\n"
            "Варианты:\n"
            "1) отправить файл меньше 20MB,\n"
            "2) поднять локальный telegram-bot-api сервер и указать "
            "TELEGRAM_BOT_API_BASE_URL/TELEGRAM_BOT_API_FILE_URL в .env."
        )
        return

    status = await update.effective_message.reply_text("Файл получен. Начинаю обработку...")

    ensure_dirs()
    local_input = Path(config.INPUT_FOLDER) / f"tg_{update.effective_chat.id}_{update.effective_message.message_id}{ext}"
    local_output = Path(config.OUTPUT_FOLDER) / f"{local_input.stem}.txt"

    try:
        tg_file = await context.bot.get_file(file_id)
        await tg_file.download_to_drive(custom_path=str(local_input))
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        if "File is too big" in msg:
            await status.edit_text(
                "Ошибка скачивания: Telegram Bot API вернул 'File is too big'. "
                "Для больших файлов нужен локальный telegram-bot-api сервер "
                "или файл до ~20MB."
            )
        else:
            await status.edit_text(f"Ошибка скачивания файла: {exc}")
        return

    try:
        async with PROCESS_LOCK:
            await status.edit_text("Обрабатываю файл, это может занять несколько минут...")
            result_path = await asyncio.to_thread(run_pipeline, local_input, local_output, False)

        with result_path.open("rb") as output_fh:
            await update.effective_message.reply_document(
                document=output_fh,
                filename=result_path.name,
                caption="Готово. Вот транскрибация.",
            )

        await status.edit_text("Обработка завершена.")
    except Exception as exc:  # noqa: BLE001
        logging.exception("Telegram pipeline failed")
        await status.edit_text(f"Ошибка обработки: {exc}")
    finally:
        local_input.unlink(missing_ok=True)


def main() -> None:
    setup_logging()
    if not config.TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in .env")

    builder = Application.builder().token(config.TELEGRAM_BOT_TOKEN)
    if config.TELEGRAM_BOT_API_BASE_URL:
        builder = builder.base_url(config.TELEGRAM_BOT_API_BASE_URL)
    if config.TELEGRAM_BOT_API_FILE_URL:
        builder = builder.base_file_url(config.TELEGRAM_BOT_API_FILE_URL)
    application = builder.build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(
        MessageHandler(filters.Document.ALL | filters.AUDIO | filters.VIDEO | filters.VOICE, handle_media)
    )

    logging.info("Telegram bot started")
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
