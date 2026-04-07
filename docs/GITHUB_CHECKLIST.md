# GitHub Checklist

Перед публикацией проверьте:

- `.env` не попадает в commit.
- В `output/` нет файлов, добавленных в индекс.
- В `input/` нет реальных записей, добавленных в индекс.
- `logs/`, `.venv/`, `.pytest_cache/`, `.tmp_*/` не попадают в commit.
- В документации нет реальных API-ключей, Telegram-токенов и персональных данных клиентов.
- Реальные аудио/видео записи не добавлены в репозиторий.
- `.planning/` уже отслеживается Git; публикуйте её только если хотите открыть внутренние планы разработки.

Команды проверки:

```powershell
git status --short
git diff --cached --name-only
```

Если файл был случайно добавлен в индекс:

```powershell
git restore --staged <path>
```

Не используйте `git reset --hard`, если в рабочем дереве есть незакоммиченные изменения.

Рекомендуемый минимальный набор для commit:

```text
README.md
.env.example
.gitignore
requirements.txt
main.py
telegram_bot.py
psycho_transcriber/
tests/
docs/
SECURITY.md
```
