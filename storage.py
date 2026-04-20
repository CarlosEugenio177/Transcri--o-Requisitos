from pathlib import Path
from typing import Any

from utils import load_json, save_json, utc_now_iso


class StateManager:
    def __init__(self, state_file: Path) -> None:
        self.state_file = state_file
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.state_file.exists():
            save_json(self.state_file, {"files": {}})

    def is_processed(self, file_hash: str) -> bool:
        record = self.get_record(file_hash)
        return bool(record and record.get("status") == "processed")

    def is_in_progress(self, file_hash: str) -> bool:
        record = self.get_record(file_hash)
        return bool(record and record.get("status") == "in_progress")

    def get_record(self, file_hash: str) -> dict[str, Any] | None:
        data = load_json(self.state_file, default={"files": {}})
        return data.get("files", {}).get(file_hash)

    def mark_in_progress(self, file_hash: str, file_path: Path) -> None:
        self._upsert(
            file_hash,
            {
                "file_name": file_path.name,
                "file_path": str(file_path),
                "status": "in_progress",
                "updated_at": utc_now_iso(),
            },
        )

    def mark_processed(
        self,
        file_hash: str,
        file_path: Path,
        payload: dict[str, Any],
        outputs: dict[str, str],
    ) -> None:
        self._upsert(
            file_hash,
            {
                "file_name": file_path.name,
                "file_path": str(file_path),
                "status": "processed",
                "updated_at": utc_now_iso(),
                "transcription_model": payload.get("transcription", {}).get("model"),
                "estimated_cost_usd": payload.get("cost", {}).get("estimated_usd"),
                "duration_seconds": payload.get("media", {}).get("duration_seconds"),
                "outputs": outputs,
            },
        )

    def mark_failed(self, file_hash: str, file_path: Path, error_message: str) -> None:
        self._upsert(
            file_hash,
            {
                "file_name": file_path.name,
                "file_path": str(file_path),
                "status": "failed",
                "updated_at": utc_now_iso(),
                "error": error_message,
            },
        )

    def _upsert(self, file_hash: str, record: dict[str, Any]) -> None:
        data = load_json(self.state_file, default={"files": {}})
        existing = data["files"].get(file_hash, {})
        data["files"][file_hash] = {**existing, **record}
        save_json(self.state_file, data)
