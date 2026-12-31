
from pathlib import Path

from pypdf import PdfReader


def extract_pdf_text(file_path: Path) -> str:
    if not file_path.is_file():
        raise FileNotFoundError("PDF file not found")

    reader = PdfReader(str(file_path), strict=True)

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported")

    if len(reader.pages) > 500:
        raise ValueError("PDF exceeds the 500-page limit")

    extracted_pages = []

    for page in reader.pages:
        page_text = page.extract_text() or ""
        extracted_pages.append(page_text)

    extracted_text = "\n\n".join(extracted_pages).strip()

    if not extracted_text:
        raise ValueError("No extractable text found in PDF")

    return extracted_text
