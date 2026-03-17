# Phase 2: Diarization + Roles - Context

**Gathered:** 2026-03-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Выполнить диаризацию, сопоставить текст и спикеров, назначить роли.
</domain>

<decisions>
## Implementation Decisions

### Перекрытия речи
- Спикер сегмента определяется по доминирующему overlap по времени.
- Короткие перекрытия отдельно не обрабатываются.
- В тексте помечать перекрытия меткой `[OVERLAP]` перед репликой.
- Логи перекрытий не писать.

### Короткие сегменты
- Порог: <= 0.3 сек.
- Действие: сливать с ближайшим сегментом.
- Применять ко всем спикерам.
- Не логировать отдельно.

### Назначение ролей
- Если 2 спикера: психолог определяется по числу вопросов в первом чанке (у кого больше вопросов).
- Если >2 спикера: использовать `Спикер 1..N`.
- Подписи в тексте: `Психолог:` / `Клиент:`.
- Нестабильные speaker_id не стабилизировать (оставить как есть).
- При ошибке диаризации: продолжать (не стоп).

### Claude's Discretion
- Как именно считать вопрос (знак `?` как эвристика).
</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `psycho_transcriber/transcribe.py` возвращает сегменты с таймкодами
- `psycho_transcriber/main.py` формирует `merged_segments`

### Established Patterns
- Последовательная обработка и сортировка сегментов

### Integration Points
- Диаризация подключается после `merged_segments` и WAV
</code_context>

<specifics>
## Specific Ideas

- Психолог определяется по числу вопросов в первом чанке.
</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed within phase scope.
</deferred>

---
*Phase: 02-diarization-roles*
*Context gathered: 2026-03-17*
