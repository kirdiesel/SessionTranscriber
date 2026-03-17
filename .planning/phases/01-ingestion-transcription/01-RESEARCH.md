# Phase 1 Research — Ingestion + Transcription

**Goal:** Produce a merged, timestamped transcript from `.webm` input (no diarization)
**Date:** 2026-03-17

## Summary

Phase 1 is a linear pipeline: locate input -> validate -> extract WAV -> split into <=9 min chunks -> transcribe each chunk with Whisper -> offset timestamps -> merge into one timeline. Key planning risks are ffmpeg availability, chunk duration correctness, and timestamp offset consistency.

## Key Implementation Notes

- **Input validation:** Fail fast on missing input or missing API key; warn-but-continue on size/duration limit breaches (per context).
- **FFmpeg extraction:** Fixed params: mono, 16 kHz WAV. Use deterministic output path in temp dir.
- **Chunking:** Duration-based slicing, no overlap. Ensure deterministic file ordering.
- **Transcription:** `whisper-1` with `response_format=verbose_json` to get timestamps. Retry with exponential backoff 1s/2s/4s; stop after 3 failures.
- **Timestamp offsets:** Add chunk start time (seconds) to each segment start/end before merging. Validate that merged timestamps are monotonic.

## Risks / Gotchas

- ffmpeg missing or PATH misconfigured.
- Chunking that accidentally exceeds 9 minutes due to rounding.
- Timestamp offset bugs leading to non-monotonic segments.
- Transcription errors that leave partial results.

## Validation Architecture

- **Framework:** pytest (lightweight, good for pure functions)
- **Focus:** unit tests for chunking, timestamp offset, and input validation; no API calls in tests.
- **Wave 0:** add minimal test scaffolding and a few deterministic fixtures.

## Suggested Tests

- **Chunk length test:** Given synthetic 20-min WAV, ensure exactly 3 chunks and each <= 9 minutes.
- **Offset test:** Given mock segments and chunk start times, ensure output timestamps are correct and monotonic.
- **Input validation test:** Missing input or missing API key produces clear error and exits.

---
*Phase: 01-ingestion-transcription*
