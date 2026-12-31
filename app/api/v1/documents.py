
import uuid
from typing import Annotated
from pathlib import Path


from fastapi.responses import FileResponse
from fastapi import UploadFile, File
from pathlib import Path

from app.services.storage import save_pdf
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.repositories import documents as document_repository
from app.schemas.document import (
    DocumentCreate,
    DocumentResponse,
    DocumentUpdate,
)

router = APIRouter(prefix="/documents", tags=["Documents"])

DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_document(
    payload: DocumentCreate,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return await document_repository.create_document(
        db,
        payload.model_dump(),
        owner_id=current_user.id,
    )


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    db: DatabaseSession,
    current_user: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await document_repository.get_documents(
        db,
        owner_id=current_user.id,
        offset=offset,
        limit=limit,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def retrieve_document(
    document_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    document = await document_repository.get_document(
        db,
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return document


@router.patch("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    document = await document_repository.get_document(
        db,
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return await document_repository.update_document(
        db,
        document,
        payload.model_dump(exclude_unset=True),
    )



@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_document(
    document_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    document = await document_repository.get_document(
        db,
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    file_path = Path("storage") / document.storage_key

    await document_repository.delete_document(db, document)

    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        # Log this failure in the production implementation.
        pass

    return Response(status_code=status.HTTP_204_NO_CONTENT)

async def upload_document(
    db: DatabaseSession,
    current_user: CurrentUser,
    file: UploadFile = File(...),
):
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF files are supported",
        )

    if not file.filename or Path(file.filename).name != file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    try:
        storage_key, file_size = await save_pdf(file)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    document_data = {
        "title": Path(file.filename).stem,
        "original_filename": file.filename,
        "content_type": "application/pdf",
        "size_bytes": file_size,
    }

    try:
        document = await document_repository.create_document(
            db,
            document_data,
            owner_id=current_user.id,
            storage_key=storage_key,
        )
    except Exception:
        from pathlib import Path as FilePath

        stored_file = FilePath("storage") / storage_key
        stored_file.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    return document

@router.get("/{document_id}/download")
async def download_document(
    document_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    document = await document_repository.get_document(
        db,
        document_id,
        owner_id=current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    file_path = Path("storage") / document.storage_key

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file not found",
        )

    return FileResponse(
        path=file_path,
        media_type=document.content_type,
        filename=document.original_filename,
    )
