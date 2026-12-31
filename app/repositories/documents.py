import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


async def create_document(
    db: AsyncSession,
    document_data: dict,
) -> Document:
    document = Document(
        storage_key=f"documents/{uuid.uuid4()}",
        **document_data,
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    return document


async def get_document(
    db: AsyncSession,
    document_id: uuid.UUID,
) -> Document | None:
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    return result.scalar_one_or_none()


async def get_documents(
    db: AsyncSession,
    offset: int = 0,
    limit: int = 20,
) -> list[Document]:
    result = await db.execute(
        select(Document)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all())


async def update_document(
    db: AsyncSession,
    document: Document,
    update_data: dict,
) -> Document:
    for field, value in update_data.items():
        setattr(document, field, value)

    await db.commit()
    await db.refresh(document)

    return document


async def delete_document(
    db: AsyncSession,
    document: Document,
) -> None:
    await db.delete(document)
    await db.commit()