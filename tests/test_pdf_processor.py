
from pathlib import Path

import pytest

from app.services.pdf_processor import extract_pdf_text


def test_missing_pdf_file():
    missing_file = Path("storage/nonexistent.pdf")

    with pytest.raises(FileNotFoundError):
        extract_pdf_text(missing_file)


def test_invalid_pdf_file(tmp_path):
    invalid_file = tmp_path / "invalid.pdf"
    invalid_file.write_bytes(b"This is not a PDF file")

    with pytest.raises(Exception):
        extract_pdf_text(invalid_file)
