# Architecture Research

**Domain:** Local Python audio/video transcription + diarization CLI
**Researched:** 2026-03-16
**Confidence:** MEDIUM

## Standard Architecture

### System Overview

```
+--------------------+     +------------------+     +-------------------+
| Input (.webm)      | --> | Audio Extractor  | --> | Chunker           |
| input/ folder      |     | ffmpeg -> wav    |     | <=9 min chunks    |
+--------------------+     +------------------+     +-------------------+
                                                         |
                                                         v
                                                +-------------------+
                                                | Whisper API Client |
                                                | transcriptions     |
                                                +-------------------+
                                                         |
                                                         v
                                                +-------------------+
                                                | Timestamp Merger   |
                                                | offset + merge     |
                                                +-------------------+
                                                         |
                                                         v
                                                +-------------------+
                                                | Diarization        |
                                                | pyannote.audio     |
                                                +-------------------+
                                                         |
                                                         v
                                                +-------------------+
                                                | Role Mapper        |
                                                | Psych/Client       |
                                                +-------------------+
                                                         |
                                                         v
                                                +-------------------+
                                                | Writer + Logs      |
                                                | output/*.txt       |
                                                +-------------------+
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| main.py | Orchestrate pipeline | CLI entrypoint with stage logging |
| transcribe.py | Whisper API calls + retries | OpenAI SDK |
| chunker.py | Split WAV into chunks | pydub + filesystem |
| diarize.py | Speaker diarization | pyannote.audio Pipeline |
| utils.py | Time formatting, IO helpers | Pure Python |
| config.py | Constants + env | dotenv + os.getenv |

## Recommended Project Structure

```
psycho_transcriber/
  main.py           # pipeline orchestration
  config.py         # constants/env
  transcribe.py     # whisper API
  chunker.py        # audio splitting
  diarize.py        # speaker diarization
  utils.py          # helper utils
input/
output/
logs/
```

### Structure Rationale

- **psycho_transcriber/**: isolated modules keep pipeline steps testable
- **input/output/logs**: matches user workflow and simplifies docs

## Architectural Patterns

### Pattern 1: Pipeline Orchestration

**What:** Linear pipeline with clear stage boundaries
**When to use:** CLI batch processing
**Trade-offs:** Simple but less flexible for parallelization

### Pattern 2: Idempotent Stages

**What:** Each stage can be rerun without corrupting data
**When to use:** Long-running jobs with retries
**Trade-offs:** Requires consistent file naming

## Data Flow

### Request Flow

```
User runs main.py
    -> locate input file
    -> ffmpeg extract wav
    -> split wav into chunks
    -> Whisper transcription per chunk
    -> offset timestamps + merge
    -> diarize full audio
    -> align segments + role labels
    -> write output file
```

### Key Data Flows

1. **Audio extraction:** `.webm` -> mono 16k WAV
2. **Chunked transcription:** WAV chunks -> segments with timestamps
3. **Alignment:** diarization segments + transcript segments -> role-labeled transcript

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| Single file | sequential pipeline OK |
| Multiple files | add file queue + per-file temp dirs |

## Anti-Patterns

### Anti-Pattern 1: Transcribe full file without chunking

**What people do:** Send large file to Whisper
**Why it's wrong:** 25 MB limit causes failures
**Do this instead:** Chunk to <=9 minutes

### Anti-Pattern 2: Aligning speakers by naive index

**What people do:** Match speaker segment i to transcript segment i
**Why it's wrong:** Segment counts rarely align
**Do this instead:** Align by overlapping time ranges

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| OpenAI Whisper API | REST via OpenAI SDK | 25 MB upload limit |
| pyannote pipelines | Hugging Face model hub | Requires access token |

## Sources

- https://platform.openai.com/docs/guides/speech-to-text — file size limit, transcription endpoint
- https://pypi.org/project/pyannote-audio/ — diarization pipeline examples

---
*Architecture research for: Local Python audio/video transcription + diarization CLI*
*Researched: 2026-03-16*
