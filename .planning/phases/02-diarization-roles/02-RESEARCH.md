# Phase 2 Research � Diarization + Roles

**Goal:** Assign speakers and map to roles
**Date:** 2026-03-17

## Summary

Phase 2 runs diarization on full audio, aligns diarization segments with transcript segments by time overlap, then assigns roles using the rules from CONTEXT.md. Key risks: diarization model access (token), overlap handling, and stability of short segments.

## Key Implementation Notes

- **Diarization:** Use `pyannote.audio` pipeline on the full WAV (not per-chunk) to get speaker segments.
- **Alignment:** For each transcript segment, pick speaker with max overlap; tag `[OVERLAP]` when overlap is present.
- **Short segments:** Merge <=0.3s segments into nearest neighbor.
- **Role mapping (2 speakers):** Count question marks in first chunk; speaker with more questions = ��������.
- **Fallback:** If diarization fails, continue (no stop) but preserve transcript.

## Risks / Gotchas

- Missing Hugging Face token or gated model access.
- Unstable diarization IDs across segments.
- Overlap edge cases causing mis-attribution.

## Validation Architecture

- **Framework:** pytest
- **Focus:** unit tests for overlap-based alignment, short-segment merge, role mapping heuristic.
- **Wave 0:** add tests with synthetic segments (no external API calls).

---
*Phase: 02-diarization-roles*
