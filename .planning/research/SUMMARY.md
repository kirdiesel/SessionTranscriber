# Project Research Summary

**Project:** PsychoSessionTranscriber
**Domain:** Local Python audio/video transcription + diarization CLI
**Researched:** 2026-03-16
**Confidence:** MEDIUM

## Executive Summary

This is a local, single-command CLI that converts `.webm` psychotherapy sessions into role-separated transcripts. The research supports a straightforward Python pipeline with FFmpeg for audio extraction, Whisper API for transcription with timestamps, and pyannote.audio for diarization. The biggest risks are external dependencies: FFmpeg must be installed separately, Whisper uploads are capped at 25 MB, and pyannote diarization models require proper access tokens.

Recommended approach: keep the pipeline linear and explicit, enforce input validation early, and align transcripts to diarization by time overlap rather than index matching. This avoids the most common failure modes and preserves the core value.

## Key Findings

### Recommended Stack

Use Python 3.10+ with OpenAI SDK 2.28.0, pyannote-audio 4.0.4, and FFmpeg 8.0.1. Supporting libraries are ffmpeg-python 0.2.0, pydub 0.25.1, tqdm 4.67.3, and python-dotenv 1.2.2. FFmpeg must be installed separately; pydub relies on ffmpeg/libav for non-WAV formats.

**Core technologies:**
- OpenAI SDK — Whisper transcription via `audio.transcriptions.create`
- pyannote-audio — diarization pipeline with pretrained models
- FFmpeg — audio extraction and conversion

### Expected Features

**Must have (table stakes):**
- Audio extraction + chunking to <=9 minutes
- Whisper transcription with timestamps
- Diarization and role mapping
- Output `.txt` with timestamps

**Should have (competitive):**
- Robust retry logic for Whisper API
- Clear progress bars and logs

**Defer (v2+):**
- Multi-format ingestion beyond `.webm`
- GUI wrapper

### Architecture Approach

A linear pipeline with distinct stages (extract -> chunk -> transcribe -> merge -> diarize -> align -> write) is standard for batch transcription tools. Each stage should be idempotent to allow retries without corrupting intermediate outputs.

**Major components:**
1. Extraction + chunker — builds valid Whisper inputs
2. Whisper client — returns timestamped segments
3. Diarization + alignment — maps speakers to text

### Critical Pitfalls

1. **Missing FFmpeg** — validate `ffmpeg` on PATH before run
2. **Oversized uploads** — chunk to <=9 minutes to stay under 25 MB
3. **Diarization access errors** — require Hugging Face token

## Implications for Roadmap

### Phase 1: Ingestion + Transcription Pipeline
**Rationale:** Enables end-to-end transcript generation without diarization
**Delivers:** ffmpeg extract, chunking, Whisper transcription, timestamp offsets
**Addresses:** core ingestion + transcription features
**Avoids:** oversize upload failures

### Phase 2: Diarization + Role Mapping
**Rationale:** Delivers core value of speaker separation
**Delivers:** pyannote pipeline, alignment, role labels
**Uses:** pyannote-audio stack

### Phase 3: Output Quality + Ops
**Rationale:** Stabilize UX and reliability
**Delivers:** progress bars, logging, retries, error handling

### Phase Ordering Rationale

- Transcription must exist before diarization alignment.
- Role mapping requires diarization segments.
- Ops and polish can be layered after functional pipeline is proven.

### Research Flags

Phases needing deeper research:
- **Phase 2:** pyannote model access and token handling

Phases with standard patterns:
- **Phase 1:** chunking + Whisper API usage

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Versions verified via PyPI and FFmpeg docs |
| Features | MEDIUM | Based on domain norms |
| Architecture | MEDIUM | Standard pipeline pattern |
| Pitfalls | MEDIUM | Derived from official docs |

**Overall confidence:** MEDIUM

### Gaps to Address

- Decide whether to support optional overlap between chunks.
- Confirm diarization model access requirements in user documentation.

## Sources

### Primary (HIGH confidence)
- https://pypi.org/project/openai/
- https://pypi.org/project/pyannote-audio/
- https://pypi.org/project/ffmpeg-python/
- https://pypi.org/project/pydub/
- https://pypi.org/project/tqdm/
- https://pypi.org/project/python-dotenv/
- https://github.com/kkroening/ffmpeg-python
- https://github.com/jiaaro/pydub
- https://platform.openai.com/docs/guides/speech-to-text
- https://www.ffmpeg.org/download.html

---
*Research completed: 2026-03-16*
*Ready for roadmap: yes*
