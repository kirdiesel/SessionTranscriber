# Feature Research

**Domain:** Local Python audio/video transcription + diarization CLI
**Researched:** 2026-03-16
**Confidence:** MEDIUM

## Feature Landscape

### Table Stakes (Users Expect These)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Input folder scan | Drop-in workflow | LOW | Locate first `.webm` in `input/` |
| Audio extraction to mono 16 kHz WAV | Whisper ingestion requirement | MEDIUM | Use FFmpeg with fixed params |
| Chunking by duration | 25 MB Whisper limit | MEDIUM | Hard cap at <=9 minutes |
| Transcription with timestamps | Needed for alignment/diarization | MEDIUM | `verbose_json` response | 
| Diarization | Role separation requirement | HIGH | Requires pyannote pipeline and token |
| Role mapping | User-readable output | LOW | Map speaker IDs to roles |
| Output .txt file | Primary deliverable | LOW | Format with timestamps |
| Progress bar + logging | Usability and trust | LOW | Use tqdm + file logging |

### Differentiators (Competitive Advantage)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Auto role labeling for psych sessions | Matches domain expectation | LOW | Speaker 0/1 => roles |
| Robust retry/backoff for API | Fewer failures | MEDIUM | 3 retries with delays |
| Timestamp correction across chunks | Accurate timeline | MEDIUM | Offset by chunk start |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Real-time streaming transcription | Feels �live� | Adds complexity, not required | Offline batch only |
| Multi-format video ingestion | Convenience | Increases codec edge cases | Start with `.webm` |
| Auto-translation | Broader audience | Changes meaning in clinical context | Keep original language |

## Feature Dependencies

```
Transcription with timestamps
    --requires--> Audio extraction
                       --requires--> FFmpeg installed

Diarization
    --requires--> Transcription timeline

Role mapping
    --requires--> Diarization segments
```

### Dependency Notes

- **Transcription requires extraction:** Whisper API expects audio files.
- **Diarization requires timestamps:** Alignment needs time windows.
- **Role mapping requires diarization:** Speaker IDs must exist first.

## MVP Definition

### Launch With (v1)

- [ ] Audio extraction to mono 16 kHz WAV � required for Whisper
- [ ] Chunking to <=9 minutes � avoids API size limits
- [ ] Transcription with timestamps � enables alignment
- [ ] Diarization + role mapping � core value
- [ ] Output .txt with timestamps � deliverable

### Add After Validation (v1.x)

- [ ] Optional JSON export � for downstream tooling
- [ ] Better speaker naming rules � configurable role map

### Future Consideration (v2+)

- [ ] GUI wrapper � convenience after CLI proves value
- [ ] Additional input formats � mp4, mkv, wav

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Role-separated transcript | HIGH | HIGH | P1 |
| Chunking + offsets | HIGH | MEDIUM | P1 |
| Logging + progress | MEDIUM | LOW | P2 |
| JSON export | MEDIUM | LOW | P2 |
| Multi-format input | MEDIUM | MEDIUM | P3 |

## Competitor Feature Analysis

| Feature | Competitor A | Competitor B | Our Approach |
|---------|--------------|--------------|--------------|
| Speaker diarization | WhisperX | Rev.ai | Local pyannote pipeline |
| Role labeling | Manual | Not supported | Hardcoded psych roles |

## Sources

- https://platform.openai.com/docs/guides/speech-to-text � Whisper file size limits and timestamp options
- https://pypi.org/project/pyannote-audio/ � diarization pipeline example

---
*Feature research for: Local Python audio/video transcription + diarization CLI*
*Researched: 2026-03-16*
