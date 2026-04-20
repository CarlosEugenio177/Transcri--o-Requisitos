from pathlib import Path

from docx import Document


def write_transcript_docx(output_path: Path, original_filename: str, payload: dict) -> None:
    document = Document()
    document.add_heading(original_filename, level=0)

    document.add_paragraph(f"Data/hora: {payload.get('created_at', '-')}")
    document.add_paragraph(f"Arquivo original: {original_filename}")
    document.add_paragraph(f"Modelo: {payload.get('transcription_model', '-')}")

    document.add_heading("Metadados", level=1)
    document.add_paragraph(f"Duracao (s): {payload.get('duration_seconds')}")
    document.add_paragraph(f"Idioma: {payload.get('language') or 'nao identificado'}")
    document.add_paragraph(f"Status: {payload.get('status')}")
    document.add_paragraph(f"Custo estimado (USD): {payload.get('estimated_cost_usd')}")

    document.add_heading("Transcricao completa", level=1)
    document.add_paragraph(payload.get("text") or "")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
