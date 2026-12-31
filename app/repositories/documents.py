
import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


async def create_document(
    db: AsyncSession,
    document_data: dict,
    owner_id: uuid.UUID,
    storage_key: str | None = None,
) -> Document:
    document = Document(
        storage_key=storage_key or f"documents/{uuid.uuid4()}",
        owner_id=owner_id,
        **document_data,
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    return document


async def get_document(
    db: AsyncSession,
    document_id: uuid.UUID,
    owner_id: uuid.UUID,
) -> Document | None:
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id,
        )
    )

    return result.scalar_one_or_none()


async def get_documents(
    db: AsyncSession,
    owner_id: uuid.UUID,
    offset: int = 0,
    limit: int = 20,
) -> list[Document]:
    result = await db.execute(
        select(Document)
        .where(Document.owner_id == owner_id)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return list(result.scalars().all())


async def search_documents(
    db: AsyncSession,
    owner_id: uuid.UUID,
    search_term: str,
    offset: int = 0,
    limit: int = 20,
) -> list[Document]:
    pattern = f"%{search_term.strip()}%"

    result = await db.execute(
        select(Document)
        .where(
            Document.owner_id == owner_id,
            or_(
                Document.title.ilike(pattern),
                Document.original_filename.ilike(pattern),
                Document.description.ilike(pattern),
            ),
        )
        .order_by(Document.created_at.desc(), Document.id.desc())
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
