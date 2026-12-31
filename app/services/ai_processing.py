import logging
from uuid import UUID

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.document import Document
from app.services.ai_document import summarize_document


logger = logging.getLogger(__name__)

MAX_SUMMARY_ATTEMPTS = 3


async def process_document_summary(document_id: UUID) -> None:
    async with AsyncSessionLocal() as db:
        document = await db.scalar(
            select(Document).where(Document.id == document_id)
        )

        if document is None:
            logger.warning(
                "Document %s does not exist",
                document_id,
            )
            return

        if document.summary_status == "completed":
            return

        if document.summary_status == "processing":
            logger.warning(
                "Summary for document %s is already processing",
                document_id,
            )
            return

        if document.summary_attempts >= MAX_SUMMARY_ATTEMPTS:
            logger.warning(
                "Summary attempt limit reached for document %s",
                document_id,
            )
            return

        if not document.extracted_text:
            document.summary_status = "failed"
            document.summary_error = "Document text is unavailable"
            await db.commit()
            return

        document.summary_status = "processing"
        document.summary_attempts += 1
        document.summary_error = None

        await db.commit()

        try:
            summary = await summarize_document(
                title=document.title,
                document_text=document.extracted_text,
            )

            document.ai_summary = summary
            document.summary_status = "completed"
            document.summary_error = None

            await db.commit()

            logger.info(
                "AI summary generated for document %s",
                document_id,
            )

        except Exception:
            await db.rollback()

            failed_document = await db.scalar(
                select(Document).where(Document.id == document_id)
            )

            if failed_document is not None:
                failed_document.summary_status = "failed"
                failed_document.summary_error = (
                    "AI summarization failed. Please retry."
                )
                await db.commit()

            logger.exception(
                "AI summarization failed for document %s",
                document_id,
            )