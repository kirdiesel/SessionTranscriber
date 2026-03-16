# Stack Research

**Domain:** Local Python audio/video transcription + diarization CLI
**Researched:** 2026-03-16
**Confidence:** MEDIUM

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.10+ | Runtime for CLI tool | Required by `pyannote-audio` and widely supported across OSes | 
| OpenAI Python SDK | 2.28.0 | Whisper API client for transcription | Official SDK, supports `audio.transcriptions.create` | 
| pyannote-audio | 4.0.4 | Speaker diarization pipeline | State-of-the-art diarization toolkit with pretrained pipelines | 
| FFmpeg (system) | 7.1.3 | Audio extraction/format conversion | Industry-standard CLI for media conversion | 

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| ffmpeg-python | 0.2.0 | Thin Python wrapper for FFmpeg CLI | When you want Python orchestration instead of raw subprocess calls |
| pydub | 0.25.1 | Audio slicing/export | Chunking WAV into <=9 minute segments |
| tqdm | 4.67.3 | Progress bar | Show progress per pipeline stage |
| python-dotenv | 1.2.2 | Load OPENAI_API_KEY | Local dev convenience for env vars |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| pip/venv | Dependency management | Keep local CLI isolated |
| ffmpeg CLI | Media inspection | Validate input and debug codecs |

## Installation

```bash
# Core
python -m pip install openai==2.28.0 pyannote-audio==4.0.4

# Supporting
python -m pip install ffmpeg-python==0.2.0 pydub==0.25.1 tqdm==4.67.3 python-dotenv==1.2.2
```

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| OpenAI Whisper API | Local Whisper (faster-whisper/whisper.cpp) | If offline processing or cost control is required |
| pyannote-audio | WhisperX diarization | If you already use WhisperX stack and accept heavier dependencies |
| ffmpeg CLI | MoviePy | If you prefer a pure-Python API and accept extra overhead |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| Assuming ffmpeg is installed via pip | `ffmpeg-python` does not install FFmpeg binaries | Install FFmpeg separately and ensure PATH |
| Treating pydub as FFmpeg replacement | pydub requires ffmpeg/libav for non-WAV formats | Install FFmpeg and use pydub for slicing |

## Stack Patterns by Variant

**If GPU is available:**
- Use CUDA-enabled PyTorch for pyannote (faster diarization)
- Because diarization is the most compute-heavy step

**If CPU-only:**
- Keep chunk sizes conservative
- Because diarization latency can dominate runtime

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| pyannote-audio 4.0.4 | Python >=3.10 | Declared on PyPI |
| openai 2.28.0 | Python >=3.9 | Declared on PyPI |

## Sources

- https://pypi.org/project/openai/ — SDK version and Python requirement
- https://pypi.org/project/pyannote-audio/ — package version and Python requirement
- https://pypi.org/project/ffmpeg-python/ — wrapper version
- https://pypi.org/project/pydub/ — package version
- https://pypi.org/project/tqdm/ — package version
- https://pypi.org/project/python-dotenv/ — package version
- https://github.com/kkroening/ffmpeg-python — FFmpeg installation responsibility note
- https://github.com/jiaaro/pydub — ffmpeg/libav dependency note
- https://www.ffmpeg.org/download.html — latest FFmpeg release

---
*Stack research for: Local Python audio/video transcription + diarization CLI*
*Researched: 2026-03-16*
