# Pitfalls Research

**Domain:** Local Python audio/video transcription + diarization CLI
**Researched:** 2026-03-16
**Confidence:** MEDIUM

## Critical Pitfalls

### Pitfall 1: Missing FFmpeg binary

**What goes wrong:** Audio extraction fails even if ffmpeg-python is installed
**Why it happens:** ffmpeg-python is only a wrapper; it does not install FFmpeg
**How to avoid:** Check for `ffmpeg` on PATH before running pipeline
**Warning signs:** `ffmpeg: command not found` or exit code failures
**Phase to address:** Phase 1 (ingestion/extraction)

---

### Pitfall 2: Chunking mid-sentence causes context loss

**What goes wrong:** Whisper produces abrupt or repeated text at boundaries
**Why it happens:** No overlap or sentence-aware chunking
**How to avoid:** Keep chunk length small (<=9 min) and optionally add small overlap
**Warning signs:** Repeated words at chunk boundaries
**Phase to address:** Phase 1 (chunking/transcription)

---

### Pitfall 3: Diarization model access errors

**What goes wrong:** 401 or model download failures from Hugging Face
**Why it happens:** Missing or gated access token for pyannote models
**How to avoid:** Validate token presence and provide guidance
**Warning signs:** HTTP 401/403 errors when loading pipeline
**Phase to address:** Phase 2 (diarization)

---

### Pitfall 4: Timestamp drift after merge

**What goes wrong:** Output timestamps don�t align with real audio
**Why it happens:** Offsets not applied per chunk
**How to avoid:** Add chunk start time to each segment before merge
**Warning signs:** Overlapping timestamps or regressions
**Phase to address:** Phase 1 (transcription merge)

---

### Pitfall 5: Speaker/text misalignment

**What goes wrong:** Lines attributed to wrong speaker
**Why it happens:** Naive segment matching rather than overlap-based alignment
**How to avoid:** Assign speaker by maximum overlap with transcript segment
**Warning signs:** Role swaps mid-sentence
**Phase to address:** Phase 2 (alignment)

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Skip diarization | Faster MVP | Core value lost | Never (core requirement) |
| Hardcode chunk count | Simpler code | Breaks on longer files | Never |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Whisper API | Sending >25 MB file | Chunk or compress before upload |
| pyannote | Missing token | Require HF token in env |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| CPU-only diarization on 90 min files | Very long runtime | Allow GPU or warn user | Long sessions |
| Large WAV temp files | Disk pressure | Clean temp dir | Multi-file batch |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Logging raw API keys | Credential exposure | Never log secrets |
| Writing outputs to input dir | User confusion | Use dedicated output folder |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Silent failures | Loss of trust | Log and print errors |
| No progress feedback | Perceived hang | tqdm per stage |

## "Looks Done But Isn't" Checklist

- [ ] **Chunking:** Offsets applied to each segment
- [ ] **Diarization:** Speaker IDs mapped to roles
- [ ] **Output:** Timestamps formatted `[HH:MM:SS]`

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Missing FFmpeg | LOW | Install FFmpeg, rerun pipeline |
| Diarization errors | MEDIUM | Fix token, rerun diarization stage |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Missing FFmpeg | Phase 1 | Check `ffmpeg -version` |
| Chunk boundary issues | Phase 1 | Spot-check output near boundaries |
| Diarization token | Phase 2 | Load pipeline before processing |
| Misalignment | Phase 2 | Overlap-based alignment test |

## Sources

- https://github.com/kkroening/ffmpeg-python � FFmpeg must be installed separately
- https://github.com/jiaaro/pydub � ffmpeg/libav dependency
- https://platform.openai.com/docs/guides/speech-to-text � 25 MB limit and transcription API
- https://pypi.org/project/pyannote-audio/ � pipeline usage and token example

---
*Pitfalls research for: Local Python audio/video transcription + diarization CLI*
*Researched: 2026-03-16*
