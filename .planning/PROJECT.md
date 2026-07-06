# PsychoSessionTranscriber

## What This Is

A local Python utility that transcribes ��������������� ������������ from `.webm` video into a role-separated text transcript. The user drops a video into `input/`, runs `python main.py`, and gets `output/video_name.txt` with timestamps and speaker roles (�������� / ��������).

## Core Value

Turn a local `.webm` session into an accurate, role-separated transcript with a single command.

## Requirements

### Validated

(None yet � ship to validate)

### Active

- [ ] Find a `.webm` file in `input/` and validate size/duration limits
- [ ] Extract mono 16 kHz WAV audio via `ffmpeg`
- [ ] Split audio into chunks no longer than 9 minutes to satisfy Whisper API limits
- [ ] Transcribe each chunk with `whisper-1` using `verbose_json` for timestamps
- [ ] Offset timestamps by chunk start time and merge into a single timeline
- [ ] Run diarization with `pyannote.audio` and assign `speaker_id`
- [ ] Map speakers to roles (2 speakers: ��������/��������; otherwise ������ 1..N)
- [ ] Save transcript to `output/video_name.txt` in the required format
- [ ] Show progress via `tqdm` for each pipeline stage
- [ ] Log pipeline steps and errors to `logs/transcriber.log`
- [ ] Retry Whisper API calls up to 3 times on failure

### Out of Scope

- GUI application � CLI-only for v1
- Cloud hosting or web service � local-only tool
- Other input formats besides `.webm` � defer until v2
- Real-time transcription � offline batch only

## Context

- Input videos are up to 1 GB and 90 minutes, stored locally.
- OpenAI Whisper API has a 25 MB audio limit, requiring chunking before transcription.
- Speaker diarization uses `pyannote.audio`, then text segments are aligned to speaker segments.
- Output must be a simple `.txt` file with timestamps and role labels.

## Constraints

- **Input format**: `.webm` only � simplifies ingestion pipeline
- **Max file size**: 1 GB � must validate before processing
- **Max duration**: 90 minutes � assumed upper bound for processing time
- **Chunk length**: ? 9 minutes � to stay under Whisper API size limits
- **Audio extraction**: `ffmpeg` mono 16 kHz WAV � required by pipeline
- **API**: OpenAI Whisper `whisper-1` with `verbose_json`
- **Dependencies**: `openai`, `pyannote.audio`, `ffmpeg-python`, `pydub`, `tqdm`, `python-dotenv`

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Build as local Python CLI | Lowest friction for user workflow | � Pending |
| Use OpenAI Whisper API (`whisper-1`) | High-quality transcription with timestamps | � Pending |
| Use `pyannote.audio` for diarization | Reliable speaker segmentation | � Pending |
| Chunk audio to ?9 minutes | Avoid Whisper file size limit | � Pending |

---
*Last updated: 2026-03-16 after initialization*
