import argparse
import logging
import shutil
from pathlib import Path

from dotenv import load_dotenv

from audio_extractor import MediaCandidate, build_media_candidate, can_upload_directly, collect_media_metadata
from docx_writer import write_transcript_docx
from file_watcher import start_watcher
from storage import StateManager
from transcriber import OpenAITranscriber
from utils import (
    AppConfig,
    ensure_directories,
    estimate_cost_usd,
    file_is_too_small,
    get_file_hash,
    get_model_rate_usd_per_minute,
    is_supported_input,
    safe_unlink,
    save_json,
    save_text,
    setup_logging,
    utc_now_iso,
    wait_for_stable_file,
)


class TranscriptionApp:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.logger = logging.getLogger("transcription_app")
        self.state = StateManager(config.state_file)
        self.transcriber = OpenAITranscriber(config)

    def run_initial_scan(self) -> None:
        self.logger.info("Starting initial scan in %s", self.config.input_dir)
        for file_path in sorted(self.config.input_dir.glob("*.mp4")):
            self.process_file(file_path)

    def process_manual_file(self, file_path: Path) -> None:
        self.process_file(file_path, move_processed=False)

    def process_file(self, file_path: Path, move_processed: bool = True) -> None:
        file_path = file_path.resolve()
        if not file_path.exists():
            self.logger.warning("File not found: %s", file_path)
            return

        if not is_supported_input(file_path):
            self.logger.info("Ignoring unsupported file: %s", file_path.name)
            return

        is_stable, observed_sizes = wait_for_stable_file(
            file_path,
            attempts=self.config.stability_check_attempts,
            interval_seconds=self.config.stability_check_interval_seconds,
        )
        if not is_stable:
            self.logger.warning(
                "Skipping file not yet stable: %s | observed_sizes=%s",
                file_path.name,
                observed_sizes,
            )
            return

        if file_is_too_small(file_path, self.config.min_file_size_bytes):
            self.logger.warning(
                "Ignoring file smaller than threshold (%s bytes): %s",
                self.config.min_file_size_bytes,
                file_path.name,
            )
            return

        file_hash = get_file_hash(file_path)
        existing_record = self.state.get_record(file_hash)
        if self.state.is_processed(file_hash):
            self.logger.info(
                "Skipping already processed file: %s | state_status=%s",
                file_path.name,
                existing_record.get("status") if existing_record else None,
            )
            return

        if self.state.is_in_progress(file_hash):
            self.logger.info("Skipping file already in progress: %s", file_path.name)
            return

        self.state.mark_in_progress(file_hash, file_path)
        temporary_audio: Path | None = None

        try:
            media_metadata = collect_media_metadata(file_path)
            self.logger.info(
                "Preparing transcription for %s | size=%s bytes | duration=%s sec | direct_upload=%s",
                file_path.name,
                media_metadata["file_size_bytes"],
                media_metadata["duration_seconds"],
                media_metadata["can_upload_directly"],
            )

            if self.config.dry_run:
                self.logger.info("Dry-run enabled, skipping API call for %s", file_path.name)
                result_payload = self._build_payload(
                    file_path=file_path,
                    file_hash=file_hash,
                    media_metadata=media_metadata,
                    transcript={"text": "", "language": None, "segments": []},
                    status="dry-run",
                    submitted_path=None,
                    submitted_size_bytes=None,
                    used_audio_extraction=False,
                    extraction_reason=None,
                )
            else:
                try:
                    candidate = build_media_candidate(file_path, self.config)
                except Exception as exc:
                    if can_upload_directly(file_path):
                        self.logger.warning(
                            "Audio extraction failed for %s, falling back to direct upload: %s",
                            file_path.name,
                            exc,
                        )
                        candidate = MediaCandidate(path=file_path, was_extracted=False)
                    else:
                        raise

                temporary_audio = candidate.temporary_path
                self.logger.info(
                    "Submitting file for transcription: %s | extracted=%s | reason=%s",
                    candidate.path.name,
                    candidate.was_extracted,
                    candidate.extraction_reason,
                )
                transcript = self.transcriber.transcribe(candidate.path)
                result_payload = self._build_payload(
                    file_path=file_path,
                    file_hash=file_hash,
                    media_metadata=media_metadata,
                    transcript=transcript,
                    status="success",
                    submitted_path=candidate.path,
                    submitted_size_bytes=candidate.path.stat().st_size,
                    used_audio_extraction=candidate.was_extracted,
                    extraction_reason=candidate.extraction_reason,
                )

            outputs = self._write_outputs(file_path, result_payload)

            if move_processed and file_path.parent == self.config.input_dir:
                destination = self.config.processed_dir / file_path.name
                if destination.exists():
                    destination.unlink()
                shutil.move(str(file_path), str(destination))
                self.logger.info("Moved processed file to %s", destination)

            self.state.mark_processed(file_hash, file_path, result_payload, outputs)
            self.logger.info(
                "Finished processing %s | status=%s | estimated_cost_usd=%s",
                file_path.name,
                result_payload["status"],
                result_payload["cost"]["estimated_usd"],
            )
        except Exception as exc:
            self.state.mark_failed(file_hash, file_path, str(exc))
            self.logger.exception("Failed to process %s: %s", file_path.name, exc)
        finally:
            if temporary_audio:
                safe_unlink(temporary_audio)
                self.logger.info("Temporary audio cleanup finished for %s", file_path.name)

    def _write_outputs(self, file_path: Path, result_payload: dict) -> dict[str, str]:
        stem = file_path.stem
        text_output = self.config.transcripts_dir / f"{stem}.txt"
        json_output = self.config.transcripts_dir / f"{stem}.json"
        docx_output = self.config.transcripts_dir / f"{stem}.docx"

        save_text(text_output, result_payload["transcription"]["text"])
        save_json(json_output, result_payload)
        write_transcript_docx(docx_output, file_path.name, result_payload)

        self.logger.info(
            "Generated outputs for %s: %s, %s, %s",
            file_path.name,
            text_output.name,
            json_output.name,
            docx_output.name,
        )
        return {
            "txt": str(text_output),
            "json": str(json_output),
            "docx": str(docx_output),
        }

    def _build_payload(
        self,
        file_path: Path,
        file_hash: str,
        media_metadata: dict,
        transcript: dict,
        status: str,
        submitted_path: Path | None,
        submitted_size_bytes: int | None,
        used_audio_extraction: bool,
        extraction_reason: str | None,
    ) -> dict:
        duration_seconds = media_metadata["duration_seconds"]
        estimated_cost = estimate_cost_usd(self.config.transcription_model, duration_seconds)
        return {
            "status": status,
            "metadata": {
                "created_at": utc_now_iso(),
                "dry_run": self.config.dry_run,
            },
            "source": {
                "file_name": file_path.name,
                "original_path": str(file_path),
                "sha256": file_hash,
                "extension": media_metadata["file_extension"],
            },
            "media": {
                "duration_seconds": duration_seconds,
                "source_file_size_bytes": media_metadata["file_size_bytes"],
                "submitted_file_size_bytes": submitted_size_bytes,
                "can_upload_directly": media_metadata["can_upload_directly"],
                "used_audio_extraction": used_audio_extraction,
                "extraction_reason": extraction_reason,
            },
            "transcription": {
                "model": self.config.transcription_model,
                "language": transcript["language"],
                "text": transcript["text"],
                "segments": transcript["segments"],
                "segment_count": len(transcript["segments"]),
                "submitted_path": str(submitted_path) if submitted_path else None,
            },
            "cost": {
                "estimated_usd": estimated_cost,
                "rate_usd_per_minute": get_model_rate_usd_per_minute(self.config.transcription_model),
            },
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automatic MP4 transcription with OpenAI audio transcription models."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process current files in input_audio/ once and exit.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        help="Process a single file manually without watcher.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate processing without calling the OpenAI API.",
    )
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    config = AppConfig.from_env(cli_dry_run=args.dry_run)
    ensure_directories(config)
    setup_logging(config.logs_dir)

    if not config.dry_run and not config.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY nao configurada. Defina a chave no arquivo .env.")

    app = TranscriptionApp(config)

    if args.file:
        app.process_manual_file(args.file)
        return

    if config.scan_on_start:
        app.run_initial_scan()

    if args.once:
        return

    start_watcher(config.input_dir, app.process_file)


if __name__ == "__main__":
    main()
