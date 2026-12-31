
import aiofiles
from pathlib import Path
from uuid import uuid4

STORAGE_DIR = Path("storage/documents")
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


async def save_pdf(file):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid4()}.pdf"
    file_path = STORAGE_DIR / storage_name

    total_size = 0
    first_chunk = True

    try:
        async with aiofiles.open(file_path, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise ValueError("File exceeds 10 MB limit")

                if first_chunk:
                    if not chunk.startswith(b"%PDF-"):
                        raise ValueError("Invalid PDF file")
                    first_chunk = False

                await output.write(chunk)

        if total_size == 0:
            raise ValueError("Uploaded file is empty")

        return f"documents/{storage_name}", total_size

    except Exception:
        file_path.unlink(missing_ok=True)
        raise
