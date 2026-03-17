"""Configuration for PsychoSessionTranscriber."""

import os

INPUT_FOLDER = "input"
OUTPUT_FOLDER = "output"
LOG_FOLDER = "logs"
TMP_FOLDER = os.path.join(LOG_FOLDER, "tmp")

CHUNK_MINUTES = 9
MODEL = "whisper-1"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

MAX_FILE_SIZE_BYTES = 1 * 1024 * 1024 * 1024  # 1 GB
MAX_DURATION_MINUTES = 90

AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
AUDIO_CODEC = "pcm_s16le"
