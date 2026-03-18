# Phase 3: Output + UX + Ops - Context

**Gathered:** 2026-03-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Формирование выходного файла, прогресс/логи и финальная операционная обработка.
</domain>

<decisions>
## Implementation Decisions

### Формат вывода
- Пустая строка между репликами.
- Склеивать подряд идущие сегменты одного спикера.
- `[OVERLAP]` ставить перед текстом реплики.
- Таймкод только старт: `[HH:MM:SS]`.

### Файл результата
- Если файл существует — перезаписывать.
- Кодировка: UTF-8 с BOM.
- В конце файла добавлять перевод строки.
- Записывать файл целиком в конце пайплайна.

### Progress bar
- Отдельные tqdm по этапам (extraction, chunking, transcription, diarization, save).
- Показ прогресса по чанкам в транскрибации.
- Выводить прогресс в stdout.
- Без опции отключения прогресса.

### Temp файлы
- Политика из фазы 1 сохраняется.
- Очищать temp в конце пайплайна при успехе.
- Оставлять temp при ошибках.
- Логировать факт очистки кратко.

### Claude's Discretion
- Точное сообщение в логе о перезаписи output файла.
</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `psycho_transcriber/main.py` — уже формирует итоговые сегменты
- `psycho_transcriber/utils.py` — формат таймкодов

### Established Patterns
- Логирование в `logs/transcriber.log`

### Integration Points
- Вывод и progress бар добавляются в main
</code_context>

<specifics>
## Specific Ideas

- Склейка подряд идущих сегментов одного спикера перед выводом.
</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed within phase scope.
</deferred>

---
*Phase: 03-output-ux-ops*
*Context gathered: 2026-03-18*
