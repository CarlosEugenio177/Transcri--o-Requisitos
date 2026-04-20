from pathlib import Path

from docx import Document


def write_transcript_docx(output_path: Path, original_filename: str, payload: dict) -> None:
    document = Document()
    document.add_heading(original_filename, level=0)

    metadata = payload.get("metadata", {})
    media = payload.get("media", {})
    transcription = payload.get("transcription", {})
    cost = payload.get("cost", {})

    document.add_paragraph(f"Data/hora: {metadata.get('created_at', '-')}")
    document.add_paragraph(f"Arquivo original: {original_filename}")
    document.add_paragraph(f"Modelo: {transcription.get('model', '-')}")

    document.add_heading("Metadados", level=1)
    document.add_paragraph(f"Duracao (s): {media.get('duration_seconds')}")
    document.add_paragraph(f"Idioma: {transcription.get('language') or 'nao identificado'}")
    document.add_paragraph(f"Status: {payload.get('status')}")
    document.add_paragraph(f"Custo estimado (USD): {cost.get('estimated_usd')}")

    document.add_heading("Transcricao completa", level=1)
    document.add_paragraph(transcription.get("text") or "")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
