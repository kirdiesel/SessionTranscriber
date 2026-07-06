# Phase 1: Ingestion + Transcription - Context

**Gathered:** 2026-03-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Produce a merged, timestamped transcript from `.webm` input (no diarization in this phase).
</domain>

<decisions>
## Implementation Decisions

### Input Selection & Validation
- If multiple `.webm` files exist in `input/`, stop with an error (expect exactly one).
- If no `.webm` file is found, stop with a clear error.
- Non-`.webm` files in `input/` are ignored.
- If size > 1 GB or duration > 90 min, warn but continue processing.

### Chunking
- Max chunk length: 9 minutes.
- No overlap between chunks.
- Chunk naming: `chunk_001.wav`, `chunk_002.wav`, ...
- Split by duration (not by file size).

### Whisper API Errors
- Retries: exponential backoff 1s, 2s, 4s.
- After 3 failed attempts for a chunk: stop the process with an error.
- No special handling for 429/rate limits beyond normal retries.
- Log errors briefly (no sensitive data).

### Temporary Files
- Store temp WAV and chunks in `logs/tmp/`.
- Delete temp files after successful completion.
- Keep temp files on error for debugging.
- No `keep temp` flag for now.

### Claude's Discretion
- Exact wording of warning messages for size/duration limits.
</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- None (greenfield project)

### Established Patterns
- None yet

### Integration Points
- None yet
</code_context>

<specifics>
## Specific Ideas

- None beyond the decisions above.
</specifics>

<deferred>
## Deferred Ideas

- None � discussion stayed within phase scope.
</deferred>

---
*Phase: 01-ingestion-transcription*
*Context gathered: 2026-03-17*
