# Requirements: PsychoSessionTranscriber

**Defined:** 2026-03-16
**Core Value:** Turn a local `.webm` session into an accurate, role-separated transcript with a single command.

## v1 Requirements

### Input & Validation

- [x] **INPT-01**: User can drop a single `.webm` file into `input/` and the tool finds it automatically
- [x] **INPT-02**: Tool warns on input files larger than 1 GB and continues
- [x] **INPT-03**: Tool warns on videos longer than 90 minutes and continues
- [x] **INPT-04**: Tool checks that `ffmpeg` is available on PATH before processing
- [x] **INPT-05**: Tool checks that `OPENAI_API_KEY` is set before processing

### Audio Extraction

- [x] **EXTR-01**: Tool extracts mono 16 kHz WAV audio from the `.webm` using FFmpeg

### Chunking

- [x] **CHNK-01**: Tool splits audio into chunks of <=9 minutes each
- [x] **CHNK-02**: Tool outputs chunks in deterministic, ordered filenames (e.g., `chunk_001.wav`)

### Transcription

- [x] **TRNS-01**: Tool transcribes each chunk using `whisper-1` with `response_format=verbose_json`
- [x] **TRNS-02**: Tool retries failed chunk transcriptions up to 3 times
- [x] **TRNS-03**: Tool applies chunk start-time offsets to every transcript segment
- [x] **TRNS-04**: Tool merges all chunk transcripts into a single timeline

### Diarization & Alignment

- [x] **DIAR-01**: Tool runs speaker diarization on the full audio to get speaker segments
- [x] **DIAR-02**: Tool aligns transcript segments to speaker segments by time overlap

### Role Mapping & Output

- [x] **- [x] **ROLE-01**: If exactly two speakers, map to `Психолог` and `Клиентка`
- [x] **- [x] **ROLE-02**: If more than two speakers, label as `Спикер 1..N`
- [x] **OUT-01**: Tool writes `output/<video_name>.txt` with timestamps and role labels
- [x] **OUT-02**: Output format matches:
  `[HH:MM:SS]` on its own line, then role + text

### UX & Ops

- [x] **UX-01**: Tool displays a tqdm progress bar for each pipeline stage
- [x] **LOG-01**: Tool logs pipeline stages and errors to `logs/transcriber.log`

## v2 Requirements

### Usability

- **USAB-01**: Optional JSON output alongside `.txt`
- **USAB-02**: Configurable role mapping (custom labels)

### Input Formats

- **FORM-01**: Accept `.mp4` and `.wav` inputs

## Out of Scope

| Feature | Reason |
|---------|--------|
| Web app or cloud processing | v1 is local CLI only |
| Real-time streaming transcription | Not required for batch sessions |
| Automatic translation | Risk of altering clinical meaning |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| INPT-01 | Phase 1 | Complete |
| INPT-02 | Phase 1 | Complete |
| INPT-03 | Phase 1 | Complete |
| INPT-04 | Phase 1 | Complete |
| INPT-05 | Phase 1 | Complete |
| EXTR-01 | Phase 1 | Complete |
| CHNK-01 | Phase 1 | Complete |
| CHNK-02 | Phase 1 | Complete |
| TRNS-01 | Phase 1 | Complete |
| TRNS-02 | Phase 1 | Complete |
| TRNS-03 | Phase 1 | Complete |
| TRNS-04 | Phase 1 | Complete |
| DIAR-01 | Phase 2 | Complete |
| DIAR-02 | Phase 2 | Complete |
| - [x] **ROLE-01**: If exactly two speakers, map to `Психолог` and `Клиентка`
| - [x] **ROLE-02**: If more than two speakers, label as `Спикер 1..N`
| OUT-01 | Phase 3 | Complete |
| OUT-02 | Phase 3 | Complete |
| UX-01 | Phase 3 | Complete |
| LOG-01 | Phase 3 | Complete |

**Coverage:**
- v1 requirements: 19 total
- Mapped to phases: 19
- Unmapped: 0 ?

---
*Requirements defined: 2026-03-16*
*Last updated: 2026-03-16 after initial definition*
