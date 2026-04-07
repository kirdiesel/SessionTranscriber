"""Tkinter desktop control panel."""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from . import config
from .main import run_pipeline, setup_logging
from .utils import ALLOWED_MEDIA_SUFFIXES, ensure_dirs


class TranscriberApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PsychoSessionTranscriber")
        self.root.geometry("760x460")
        self.root.minsize(680, 420)
        self.bot_process: Optional[subprocess.Popen[str]] = None
        self.worker_thread: Optional[threading.Thread] = None
        self.events: queue.Queue[str] = queue.Queue()

        self.status_var = tk.StringVar(value="Готово")
        self.bot_var = tk.StringVar(value="Telegram-бот: остановлен")

        self._build_ui()
        self._poll_events()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        title = ttk.Label(frame, text="Панель транскрибации", font=("Segoe UI", 16, "bold"))
        title.pack(anchor=tk.W)

        status_frame = ttk.Frame(frame)
        status_frame.pack(fill=tk.X, pady=(12, 8))
        ttk.Label(status_frame, textvariable=self.status_var).pack(anchor=tk.W)
        ttk.Label(status_frame, textvariable=self.bot_var).pack(anchor=tk.W)

        buttons = ttk.Frame(frame)
        buttons.pack(fill=tk.X, pady=8)

        self.start_bot_button = ttk.Button(buttons, text="Запустить Telegram-бота", command=self.start_bot)
        self.start_bot_button.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_bot_button = ttk.Button(buttons, text="Остановить Telegram-бота", command=self.stop_bot)
        self.stop_bot_button.pack(side=tk.LEFT, padx=(0, 8))

        self.pick_file_button = ttk.Button(buttons, text="Выбрать файл на ПК", command=self.pick_and_process_file)
        self.pick_file_button.pack(side=tk.LEFT)

        self.log_text = tk.Text(frame, height=16, wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=(12, 0))

        self._refresh_buttons()

    def _log(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{stamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _queue_log(self, message: str) -> None:
        self.events.put(message)

    def _poll_events(self) -> None:
        while True:
            try:
                self._log(self.events.get_nowait())
            except queue.Empty:
                break
        self._refresh_buttons()
        self.root.after(500, self._poll_events)

    def _refresh_buttons(self) -> None:
        running = self.bot_process is not None and self.bot_process.poll() is None
        busy = self.worker_thread is not None and self.worker_thread.is_alive()
        self.bot_var.set("Telegram-бот: запущен" if running else "Telegram-бот: остановлен")
        self.start_bot_button.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.stop_bot_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.pick_file_button.configure(state=tk.DISABLED if busy else tk.NORMAL)

    def start_bot(self) -> None:
        if not config.TELEGRAM_BOT_TOKEN:
            messagebox.showerror("Telegram", "TELEGRAM_BOT_TOKEN не задан в .env")
            return
        if self.bot_process is not None and self.bot_process.poll() is None:
            self._queue_log("Telegram-бот уже запущен.")
            return

        bot_script = config.BASE_DIR / "telegram_bot.py"
        self.bot_process = subprocess.Popen(
            [sys.executable, str(bot_script)],
            cwd=str(config.BASE_DIR),
            text=True,
        )
        self.status_var.set("Telegram-бот запущен")
        self._queue_log(f"Telegram-бот запущен, pid={self.bot_process.pid}")

    def stop_bot(self) -> None:
        if self.bot_process is None or self.bot_process.poll() is not None:
            self._queue_log("Telegram-бот уже остановлен.")
            return

        pid = self.bot_process.pid
        self.bot_process.terminate()
        try:
            self.bot_process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.bot_process.kill()
            self.bot_process.wait(timeout=8)
        self._queue_log(f"Telegram-бот остановлен, pid={pid}")
        self.status_var.set("Telegram-бот остановлен")

    def pick_and_process_file(self) -> None:
        initial_dir = config.FILE_DIALOG_INITIAL_DIR or str(Path.home())
        filetypes = [
            ("Media files", "*.webm *.m4a *.wav *.mp3 *.ogg *.oga *.mp4 *.mov *.mkv"),
            ("All files", "*.*"),
        ]
        selected = filedialog.askopenfilename(
            title="Выберите файл для транскрибации",
            initialdir=initial_dir,
            filetypes=filetypes,
        )
        if not selected:
            return

        input_path = Path(selected)
        if input_path.suffix.lower() not in ALLOWED_MEDIA_SUFFIXES:
            messagebox.showerror("Файл", f"Неподдерживаемый формат: {input_path.suffix}")
            return

        self.worker_thread = threading.Thread(
            target=self._process_file_worker,
            args=(input_path,),
            daemon=True,
        )
        self.worker_thread.start()
        self.status_var.set("Обработка файла запущена")
        self._queue_log(f"Локальный файл поставлен в обработку: {input_path}")

    def _process_file_worker(self, input_path: Path) -> None:
        try:
            ensure_dirs()
            output_path = run_pipeline(input_path=input_path, output_path=None, show_progress=False)
            self._queue_log(f"Готово: {output_path}")
            self.status_var.set("Обработка завершена")
        except Exception as exc:  # noqa: BLE001
            self._queue_log(f"Ошибка обработки: {exc}")
            self.status_var.set("Ошибка обработки")

    def _on_close(self) -> None:
        if self.bot_process is not None and self.bot_process.poll() is None:
            if messagebox.askyesno("Выход", "Остановить Telegram-бота и закрыть приложение?"):
                self.stop_bot()
            else:
                return
        self.root.destroy()


def run_gui() -> None:
    setup_logging()
    ensure_dirs()
    root = tk.Tk()
    app = TranscriberApp(root)
    app._log("Окно запущено. Выберите действие.")
    root.mainloop()
