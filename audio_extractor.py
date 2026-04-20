import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4


DIRECT_UPLOAD_EXTENSIONS = {".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav", ".webm"}
OPENAI_MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024


@dataclass
class MediaCandidate:
    path: Path
    was_extracted: bool
    temporary_path: Optional[Path] = None
    extraction_reason: str | None = None


def build_media_candidate(input_file: Path, config: Any) -> MediaCandidate:
    should_extract = config.force_audio_extraction or not _can_upload_directly(input_file)
    if not should_extract:
        return MediaCandidate(path=input_file, was_extracted=False)

    extraction_reason = (
        "forced_by_config" if config.force_audio_extraction else "direct_upload_not_supported"
    )
    extracted_path = extract_audio_to_temp(
        input_file=input_file,
        temp_dir=config.temp_dir,
        audio_format=config.audio_format,
        bitrate=config.audio_bitrate,
    )
    return MediaCandidate(
        path=extracted_path,
        was_extracted=True,
        temporary_path=extracted_path,
        extraction_reason=extraction_reason,
    )


def collect_media_metadata(input_file: Path) -> dict:
    return {
        "file_size_bytes": input_file.stat().st_size,
        "duration_seconds": probe_duration_seconds(input_file),
        "can_upload_directly": _can_upload_directly(input_file),
        "file_extension": input_file.suffix.lower(),
    }


def extract_audio_to_temp(
    input_file: Path,
    temp_dir: Path,
    audio_format: str = "mp3",
    bitrate: str = "64k",
) -> Path:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError(
            "ffmpeg nao encontrado no PATH. Instale o ffmpeg ou use envio direto com arquivos menores."
        )

    temp_dir.mkdir(parents=True, exist_ok=True)
    output_file = temp_dir / f"{input_file.stem}-{uuid4().hex[:8]}.{audio_format}"

    command = [
        ffmpeg_path,
        "-y",
        "-i",
        str(input_file),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        bitrate,
        str(output_file),
    ]
    _run_subprocess(command, "Falha ao extrair audio com ffmpeg")
    return output_file


def probe_duration_seconds(input_file: Path) -> Optional[float]:
    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        return None

    command = [
        ffprobe_path,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(input_file),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        return round(float(result.stdout.strip()), 2)
    except (subprocess.CalledProcessError, ValueError):
        return None


def _can_upload_directly(input_file: Path) -> bool:
    return (
        input_file.suffix.lower() in DIRECT_UPLOAD_EXTENSIONS
        and input_file.stat().st_size <= OPENAI_MAX_FILE_SIZE_BYTES
    )


def can_upload_directly(input_file: Path) -> bool:
    return _can_upload_directly(input_file)


def _run_subprocess(command: list[str], error_message: str) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{error_message}: {exc.stderr.strip()}") from exc
