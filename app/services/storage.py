
from pathlib import Path
from uuid import uuid4

import aiofiles


STORAGE_ROOT = Path("storage").resolve()
STORAGE_DIR = STORAGE_ROOT / "documents"

MAX_FILE_SIZE = 10 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


async def save_pdf(file) -> tuple[str, int]:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid4()}.pdf"
    file_path = STORAGE_DIR / storage_name

    total_size = 0
    first_chunk = True

    try:
        async with aiofiles.open(file_path, "wb") as output:
            while True:
                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise ValueError("PDF exceeds the 10 MB limit")

                if first_chunk:
                    if not chunk.startswith(b"%PDF-"):
                        raise ValueError("Invalid PDF file")

                    first_chunk = False

                await output.write(chunk)

        if total_size == 0:
            raise ValueError("Uploaded PDF is empty")

        return f"documents/{storage_name}", total_size

    except Exception:
        file_path.unlink(missing_ok=True)
        raise
