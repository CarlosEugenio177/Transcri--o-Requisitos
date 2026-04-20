import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SUPPORTED_INPUT_EXTENSIONS = {".mp4"}
DEFAULT_MODEL_PRICING_USD_PER_MINUTE = {
    "whisper-1": 0.006,
    "gpt-4o-mini-transcribe": 0.003,
    "gpt-4o-transcribe": 0.006,
    "gpt-4o-transcribe-diarize": 0.006,
}


@dataclass
class AppConfig:
    openai_api_key: str
    input_dir: Path
    processed_dir: Path
    transcripts_dir: Path
    temp_dir: Path
    logs_dir: Path
    state_file: Path
    transcription_model: str
    min_file_size_bytes: int
    dry_run: bool
    scan_on_start: bool
    force_audio_extraction: bool
    audio_format: str
    audio_bitrate: str
    stability_check_attempts: int
    stability_check_interval_seconds: float

    @classmethod
    def from_env(cls, cli_dry_run: bool = False) -> "AppConfig":
        base_dir = Path(os.getenv("BASE_DIR", Path.cwd()))
        input_dir = base_dir / os.getenv("INPUT_DIR", "input_audio")
        processed_dir = base_dir / os.getenv("PROCESSED_DIR", "processed")
        transcripts_dir = base_dir / os.getenv("TRANSCRIPTS_DIR", "transcripts")
        temp_dir = base_dir / os.getenv("TEMP_DIR", "temp_audio")
        logs_dir = base_dir / "logs"

        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            input_dir=input_dir,
            processed_dir=processed_dir,
            transcripts_dir=transcripts_dir,
            temp_dir=temp_dir,
            logs_dir=logs_dir,
            state_file=logs_dir / "state.json",
            transcription_model=os.getenv("TRANSCRIPTION_MODEL", "whisper-1"),
            min_file_size_bytes=int(os.getenv("MIN_FILE_SIZE_BYTES", "10240")),
            dry_run=cli_dry_run or _to_bool(os.getenv("DRY_RUN", "false")),
            scan_on_start=_to_bool(os.getenv("SCAN_ON_START", "true")),
            force_audio_extraction=_to_bool(os.getenv("FORCE_AUDIO_EXTRACTION", "false")),
            audio_format=os.getenv("AUDIO_FORMAT", "mp3"),
            audio_bitrate=os.getenv("AUDIO_BITRATE", "64k"),
            stability_check_attempts=int(os.getenv("STABILITY_CHECK_ATTEMPTS", "3")),
            stability_check_interval_seconds=float(
                os.getenv("STABILITY_CHECK_INTERVAL_SECONDS", "1.5")
            ),
        )


def ensure_directories(config: AppConfig) -> None:
    for directory in (
        config.input_dir,
        config.processed_dir,
        config.transcripts_dir,
        config.temp_dir,
        config.logs_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def setup_logging(logs_dir: Path) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(logs_dir / "app.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def get_file_hash(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_is_too_small(file_path: Path, min_file_size_bytes: int) -> bool:
    return file_path.stat().st_size < min_file_size_bytes


def estimate_cost_usd(model: str, duration_seconds: float | None) -> float | None:
    if duration_seconds is None:
        return None
    per_minute = get_model_rate_usd_per_minute(model)
    if per_minute is None:
        return None
    return round((duration_seconds / 60) * per_minute, 4)


def get_model_rate_usd_per_minute(model: str) -> float | None:
    return DEFAULT_MODEL_PRICING_USD_PER_MINUTE.get(model)


def is_supported_input(file_path: Path) -> bool:
    return file_path.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS


def save_text(file_path: Path, content: str) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")


def save_json(file_path: Path, data: Any) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_json(file_path: Path, default: Any) -> Any:
    if not file_path.exists():
        return default
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def wait_for_stable_file(
    file_path: Path,
    attempts: int,
    interval_seconds: float,
) -> tuple[bool, list[int]]:
    sizes: list[int] = []

    for _ in range(max(attempts, 2)):
        if not file_path.exists():
            return False, sizes
        sizes.append(file_path.stat().st_size)
        time.sleep(interval_seconds)

    if len(sizes) < 2:
        return False, sizes
    return len(set(sizes[-2:])) == 1, sizes


def safe_unlink(file_path: Path | None) -> None:
    if not file_path:
        return
    file_path.unlink(missing_ok=True)


def _to_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}
