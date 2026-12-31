
import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.document import Document
from app.services.pdf_processor import extract_pdf_text


logger = logging.getLogger(__name__)

STORAGE_ROOT = Path("storage").resolve()
MAX_PROCESSING_ATTEMPTS = 3


async def process_document(document_id: UUID) -> None:
    async with AsyncSessionLocal() as db:
        document = await db.scalar(
            select(Document).where(Document.id == document_id)
        )

        if document is None:
            logger.warning("Document %s does not exist", document_id)
            return

        if document.processing_status == "completed":
            return

        if document.processing_status == "processing":
            logger.warning(
                "Document %s is already processing",
                document_id,
            )
            return

        if document.processing_attempts >= MAX_PROCESSING_ATTEMPTS:
            logger.warning(
                "Document %s reached its processing attempt limit",
                document_id,
            )
            return

        document.processing_status = "processing"
        document.processing_attempts += 1
        document.processing_error = None

        await db.commit()

        try:
            file_path = (
                STORAGE_ROOT / document.storage_key
            ).resolve()

            if not file_path.is_relative_to(STORAGE_ROOT):
                raise ValueError("Invalid document storage path")

            extracted_text = await asyncio.to_thread(
                extract_pdf_text,
                file_path,
            )

            document.extracted_text = extracted_text
            document.processing_status = "completed"
            document.processing_error = None

            await db.commit()

            logger.info(
                "Document %s processed successfully",
                document_id,
            )

        except Exception as exc:
            await db.rollback()

            failed_document = await db.scalar(
                select(Document).where(Document.id == document_id)
            )

            if failed_document is not None:
                failed_document.processing_status = "failed"
                failed_document.extracted_text = None
                failed_document.processing_error = str(exc)[:500]

                await db.commit()

            logger.exception(
                "Failed to process document %s",
                document_id,
            )
