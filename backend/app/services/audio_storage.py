import hashlib
import os
import re
import tempfile
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path

from app.core.config import BACKEND_ROOT, get_settings


class AudioValidationError(ValueError):
    pass


@dataclass(frozen=True)
class StoredAudio:
    path: str
    mime_type: str
    size_bytes: int
    sha256: str
    duration_seconds: float | None


_FORMATS = (
    ("wav", "audio/wav", lambda value: len(value) >= 44 and value[:4] == b"RIFF" and value[8:12] == b"WAVE"),
    ("webm", "audio/webm", lambda value: value.startswith(b"\x1a\x45\xdf\xa3")),
    ("ogg", "audio/ogg", lambda value: value.startswith(b"OggS")),
    ("mp4", "audio/mp4", lambda value: len(value) >= 12 and value[4:8] == b"ftyp"),
    ("mp3", "audio/mpeg", lambda value: value.startswith(b"ID3") or (len(value) > 1 and value[0] == 0xFF and value[1] & 0xE0 == 0xE0)),
)


def identify_audio(data: bytes) -> tuple[str, str, float | None]:
    for extension, mime_type, matches in _FORMATS:
        if not matches(data):
            continue
        duration = None
        if extension == "wav":
            try:
                import io
                with wave.open(io.BytesIO(data), "rb") as source:
                    if source.getnchannels() < 1 or source.getframerate() < 1:
                        raise AudioValidationError("The WAV recording has invalid audio metadata.")
                    duration = source.getnframes() / source.getframerate()
            except (wave.Error, EOFError) as exc:
                raise AudioValidationError("The WAV recording is incomplete or invalid.") from exc
        return extension, mime_type, duration
    raise AudioValidationError("Use a supported WAV, WebM, OGG, MP4, or MP3 audio recording.")


def storage_root() -> Path:
    configured = Path(get_settings().audio_storage_dir)
    root = configured if configured.is_absolute() else BACKEND_ROOT / configured
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_audio(data: bytes, declared_duration_seconds: float) -> StoredAudio:
    settings = get_settings()
    if not data:
        raise AudioValidationError("The recording is empty. Record an answer before submitting.")
    if len(data) > settings.max_audio_upload_bytes:
        raise AudioValidationError(f"The recording exceeds the {settings.max_audio_upload_bytes // 1_000_000} MB upload limit.")
    if declared_duration_seconds <= 0:
        raise AudioValidationError("The recording is empty. Record an answer before submitting.")
    if declared_duration_seconds > settings.max_recording_seconds:
        raise AudioValidationError(f"Recordings must be {settings.max_recording_seconds} seconds or shorter.")
    extension, mime_type, actual_duration = identify_audio(data)
    duration = actual_duration if actual_duration is not None else declared_duration_seconds
    if duration <= 0 or duration > settings.max_recording_seconds:
        raise AudioValidationError(f"Recordings must be between 1 and {settings.max_recording_seconds} seconds.")
    root = storage_root()
    root.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{extension}"
    final_path = root / name
    descriptor, temporary_name = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(descriptor, "wb") as temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, final_path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return StoredAudio(name, mime_type, len(data), hashlib.sha256(data).hexdigest(), duration)


def audio_file(audio_path: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}\.(wav|webm|ogg|mp4|mp3)", audio_path or ""):
        raise FileNotFoundError
    root = storage_root()
    path = (root / audio_path).resolve()
    if path.parent != root or not path.is_file():
        raise FileNotFoundError
    return path


def remove_audio(audio_path: str | None) -> None:
    if not audio_path:
        return
    try:
        audio_file(audio_path).unlink(missing_ok=True)
    except (OSError, FileNotFoundError):
        return
