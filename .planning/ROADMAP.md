# Roadmap: PsychoSessionTranscriber

**Created:** 2026-03-16
**Granularity:** coarse

## Phase Overview

| # | Phase | Goal | Requirements | Success Criteria |
|---|-------|------|--------------|------------------|
| 1 | Ingestion + Transcription | Produce a merged, timestamped transcript from `.webm` | INPT-01..05, EXTR-01, CHNK-01..02, TRNS-01..04 | 4 |
| 2 | Diarization + Roles | Assign speaker IDs and map to roles | DIAR-01..02, ROLE-01..02 | 3 |
| 3 | Output + UX + Ops | Deliver final file with logging/progress | OUT-01..02, UX-01, LOG-01 | 3 |

---

## Phase Details

### Phase 1: Ingestion + Transcription
**Goal:** Produce a merged, timestamped transcript from `.webm` input
**Requirements:** INPT-01, INPT-02, INPT-03, INPT-04, INPT-05, EXTR-01, CHNK-01, CHNK-02, TRNS-01, TRNS-02, TRNS-03, TRNS-04
**Success Criteria:**
1. Running `python main.py` on a valid `.webm` produces a merged transcript timeline without diarization.
2. Audio extraction uses mono 16 kHz WAV, and chunk durations never exceed 9 minutes.
3. Missing `ffmpeg` or `OPENAI_API_KEY` fails fast with clear error messages.
4. Timestamp offsets are correct across chunk boundaries (e.g., a segment at +00:00:05 in chunk 2 is output at +00:10:05).

### Phase 2: Diarization + Roles
**Goal:** Assign speakers and map to roles
**Requirements:** DIAR-01, DIAR-02, ROLE-01, ROLE-02
**Success Criteria:**
1. Diarization runs successfully and returns speaker segments for the full audio.
2. Each transcript segment is assigned a speaker by time overlap (no index-based alignment).
3. Two-speaker sessions map to `Психолог` / `Клиентка`; >2 speakers map to `Спикер 1..N`.

### Phase 3: Output + UX + Ops
**Goal:** Deliver final file with logging and progress feedback
**Requirements:** OUT-01, OUT-02, UX-01, LOG-01
**Success Criteria:**
1. Output is written to `output/<video_name>.txt` in required timestamp + role format.
2. Progress bars display for extraction, chunking, transcription, diarization, and saving stages.
3. `logs/transcriber.log` records start/end, stages, and error details.

---

## Coverage

All v1 requirements are mapped to a single phase.

---
*Roadmap created: 2026-03-16*
