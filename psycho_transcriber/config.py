"""Configuration for PsychoSessionTranscriber."""

import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = BASE_DIR / ".env"

# Load project .env before reading os.getenv, even if the process starts elsewhere.
load_dotenv(ENV_PATH, override=True)


def _env_bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")

INPUT_FOLDER = "input"
OUTPUT_FOLDER = "output"
LOG_FOLDER = "logs"
TMP_FOLDER = os.path.join(LOG_FOLDER, "tmp")

CHUNK_MINUTES = 9
TRANSCRIBE_BACKEND = os.getenv("TRANSCRIBE_BACKEND", "local").strip().lower()
LOCAL_WHISPER_MODEL = os.getenv("LOCAL_WHISPER_MODEL", "large-v3")
OPENAI_TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TRANSCRIBE_LANGUAGE = os.getenv("TRANSCRIBE_LANGUAGE", "").strip().lower()
DIARIZATION_ENABLED = os.getenv("DIARIZATION_ENABLED", "1").lower() in ("1", "true", "yes", "on")

PREPROCESS_ENABLED = _env_bool("PREPROCESS_ENABLED", "1")
PREPROCESS_NOISE_REDUCTION = _env_bool("PREPROCESS_NOISE_REDUCTION", "1")
PREPROCESS_NORMALIZE_AUDIO = _env_bool("PREPROCESS_NORMALIZE_AUDIO", "1")

VAD_ENABLED = _env_bool("VAD_ENABLED", "1")
VAD_THRESHOLD = float(os.getenv("VAD_THRESHOLD", "0.6"))
VAD_FRAME_MS = int(os.getenv("VAD_FRAME_MS", "30"))
VAD_MIN_SPEECH_SEC = float(os.getenv("VAD_MIN_SPEECH_SEC", "0.25"))
VAD_MIN_SILENCE_MS = int(os.getenv("VAD_MIN_SILENCE_MS", "250"))
VAD_MERGE_GAP_SEC = float(os.getenv("VAD_MERGE_GAP_SEC", "0.5"))

SEGMENT_MIN_SEC = float(os.getenv("SEGMENT_MIN_SEC", "1.5"))
SEGMENT_MAX_SEC = float(os.getenv("SEGMENT_MAX_SEC", "10.0"))
SEGMENT_OVERLAP_RATIO = float(os.getenv("SEGMENT_OVERLAP_RATIO", "0.25"))
SEGMENT_CONTEXT_WINDOW_SEC = float(os.getenv("SEGMENT_CONTEXT_WINDOW_SEC", "45.0"))

POSTPROCESS_ENABLED = _env_bool("POSTPROCESS_ENABLED", "1")
POSTPROCESS_DICT_ENABLED = _env_bool("POSTPROCESS_DICT_ENABLED", "1")
POSTPROCESS_LLM_ENABLED = _env_bool("POSTPROCESS_LLM_ENABLED", "0")
POSTPROCESS_ROLE_ENABLED = _env_bool("POSTPROCESS_ROLE_ENABLED", "1")
POSTPROCESS_STITCH_ENABLED = _env_bool("POSTPROCESS_STITCH_ENABLED", "1")
POSTPROCESS_SAVE_DIFF = _env_bool("POSTPROCESS_SAVE_DIFF", "1")
POSTPROCESS_SAVE_RAW = _env_bool("POSTPROCESS_SAVE_RAW", "1")
POSTPROCESS_SAVE_PROCESSED = _env_bool("POSTPROCESS_SAVE_PROCESSED", "1")
POSTPROCESS_SAVE_REPORT = _env_bool("POSTPROCESS_SAVE_REPORT", "1")
POSTPROCESS_MAX_LLM_SEGMENTS = int(os.getenv("POSTPROCESS_MAX_LLM_SEGMENTS", "60"))
OPENAI_POSTPROCESS_MODEL = os.getenv("OPENAI_POSTPROCESS_MODEL", "gpt-4o-mini")
POSTPROCESS_MIN_CONFIDENCE = float(os.getenv("POSTPROCESS_MIN_CONFIDENCE", "0.45"))
POSTPROCESS_MAX_NO_SPEECH_PROB = float(os.getenv("POSTPROCESS_MAX_NO_SPEECH_PROB", "0.7"))
POSTPROCESS_MIN_AVG_LOGPROB = float(os.getenv("POSTPROCESS_MIN_AVG_LOGPROB", "-1.2"))
POSTPROCESS_ROLE_CONFIDENCE_THRESHOLD = float(os.getenv("POSTPROCESS_ROLE_CONFIDENCE_THRESHOLD", "0.68"))
POSTPROCESS_ROLE_MIN_SIGNAL = float(os.getenv("POSTPROCESS_ROLE_MIN_SIGNAL", "2.0"))
POSTPROCESS_CONTEXT_NEIGHBORS = int(os.getenv("POSTPROCESS_CONTEXT_NEIGHBORS", "2"))
POSTPROCESS_CONTEXT_WINDOW_SEC = float(
    os.getenv("POSTPROCESS_CONTEXT_WINDOW_SEC", str(SEGMENT_CONTEXT_WINDOW_SEC))
)
POSTPROCESS_SHORT_SEGMENT_SEC = float(os.getenv("POSTPROCESS_SHORT_SEGMENT_SEC", str(SEGMENT_MIN_SEC)))
POSTPROCESS_LLM_RECONSTRUCT_ENABLED = _env_bool("POSTPROCESS_LLM_RECONSTRUCT_ENABLED", "1")
POSTPROCESS_LLM_MAX_RECONSTRUCT = int(os.getenv("POSTPROCESS_LLM_MAX_RECONSTRUCT", "120"))
POSTPROCESS_LLM_MAX_REPROCESS = int(os.getenv("POSTPROCESS_LLM_MAX_REPROCESS", "80"))
POSTPROCESS_COHERENCE_TARGET = float(os.getenv("POSTPROCESS_COHERENCE_TARGET", "0.85"))
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_ALLOWED_USER_IDS = {
    int(item.strip())
    for item in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split(",")
    if item.strip().isdigit()
}
TELEGRAM_BOT_API_BASE_URL = os.getenv("TELEGRAM_BOT_API_BASE_URL", "").strip()
TELEGRAM_BOT_API_FILE_URL = os.getenv("TELEGRAM_BOT_API_FILE_URL", "").strip()
FILE_DIALOG_ENABLED = _env_bool("FILE_DIALOG_ENABLED", "1")
FILE_DIALOG_INITIAL_DIR = os.getenv("FILE_DIALOG_INITIAL_DIR", "").strip()
APP_MODE = os.getenv("APP_MODE", "local").strip().lower()
TELEGRAM_AUTOSTART = _env_bool("TELEGRAM_AUTOSTART", "0")
PIPELINE_LOCK_TIMEOUT_SEC = int(os.getenv("PIPELINE_LOCK_TIMEOUT_SEC", "3600"))


def find_duplicate_env_keys(env_path: str | Path = ENV_PATH) -> dict[str, int]:
    path = Path(env_path)
    if not path.exists():
        return {}

    counts: dict[str, int] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key = line.split("=", 1)[0].strip()
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
    return {k: v for k, v in counts.items() if v > 1}

MAX_FILE_SIZE_BYTES = 1 * 1024 * 1024 * 1024  # 1 GB
MAX_DURATION_MINUTES = 90

AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
AUDIO_CODEC = "pcm_s16le"
