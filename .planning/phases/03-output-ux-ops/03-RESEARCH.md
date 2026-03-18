# Phase 3 Research — Output + UX + Ops

**Goal:** Deliver final file with logging and progress feedback
**Date:** 2026-03-18

## Summary

Phase 3 completes output formatting, progress bars, and temp cleanup. Key risks: correct formatting, BOM encoding, and merging adjacent segments for readability.

## Key Implementation Notes

- **Output formatting:** `[HH:MM:SS]` then role line and text; blank line between entries; merge adjacent segments of same role.
- **Encoding:** UTF-8 with BOM for Windows compatibility.
- **Progress bars:** Use tqdm per stage + tqdm for chunk transcription.
- **Temp cleanup:** Remove temp files at end of successful run; keep on error.

## Validation Architecture

- **Framework:** pytest
- **Focus:** unit tests for formatting, merge adjacent segments, and file writing.
- **Wave 0:** add tests for output formatting.

---
*Phase: 03-output-ux-ops*
