from pathlib import Path
from typing import Any

from openai import OpenAI


class OpenAITranscriber:
    def __init__(self, config: Any) -> None:
        self.config = config
        self.client = OpenAI(api_key=config.openai_api_key)

    def transcribe(self, file_path: Path) -> dict:
        with file_path.open("rb") as media_file:
            response = self.client.audio.transcriptions.create(
                file=media_file,
                model=self.config.transcription_model,
                response_format="verbose_json",
                temperature=0,
            )
        return self._normalize_response(response)

    def _normalize_response(self, response: Any) -> dict:
        data = response.model_dump() if hasattr(response, "model_dump") else dict(response)
        segments = data.get("segments") or []
        return {
            "text": data.get("text", "").strip(),
            "language": data.get("language"),
            "segments": segments,
        }
