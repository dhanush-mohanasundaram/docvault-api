import logging
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.repositories import documents as document_repository
from app.schemas.document import (
    DocumentContentResponse,
    DocumentCreate,
    DocumentResponse,
    DocumentSummaryResponse,
    DocumentUpdate,
)
from app.services.ai_processing import (
    MAX_SUMMARY_ATTEMPTS,
    process_document_summary,
)
from app.services.document_processing import (
    MAX_PROCESSING_ATTEMPTS,
    process_document,
)
from app.services.storage import STORAGE_ROOT, save_pdf


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    background_tasks: BackgroundTasks,
    db: DatabaseSession,
    current_user: CurrentUser,
    file: UploadFile = File(...),
):
    storage_key = None
    database_saved = False

    try:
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

        storage_key, file_size = await save_pdf(file)

        document_data = {
            "title": Path(file.filename).stem[:255] or "Untitled document",
            "original_filename": file.filename[:255],
            "content_type": "application/pdf",
            "size_bytes": file_size,
        }

        document = await document_repository.create_document(
            db,
            document_data,
            owner_id=current_user.id,
            storage_key=storage_key,
        )

        database_saved = True

        background_tasks.add_task(
            process_document,
            document.id,
        )

        return document

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        await db.rollback()
        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to upload document",
        ) from exc

    finally:
        if storage_key is not None and not database_saved:
            stored_file = STORAGE_ROOT / storage_key

            try:
                stored_file.unlink(missing_ok=True)
            except OSError:
                logger.exception("Failed to clean up uploaded PDF")

        await file.close()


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


@router.get(
    "",
    response_model=list[DocumentResponse],
)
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


@router.get(
    "/search",
    response_model=list[DocumentResponse],
)
async def search_documents(
    db: DatabaseSession,
    current_user: CurrentUser,
    q: Annotated[str, Query(min_length=2, max_length=200)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await document_repository.search_documents(
        db,
        owner_id=current_user.id,
        search_term=q,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/{document_id}/content",
    response_model=DocumentContentResponse,
)
async def get_document_content(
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

    if document.processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Document is not ready. "
                f"Current status: {document.processing_status}"
            ),
        )

    return DocumentContentResponse(
        document_id=document.id,
        title=document.title,
        content=document.extracted_text or "",
    )


@router.post(
    "/{document_id}/summarize",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def summarize_document_endpoint(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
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

    if document.processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="PDF text extraction must complete before summarization",
        )

    if document.summary_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Summary generation is already processing",
        )

    if document.summary_status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document already has a completed summary",
        )

    if document.summary_attempts >= MAX_SUMMARY_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Maximum summary attempts reached",
        )

    document.summary_status = "pending"
    document.summary_error = None

    await db.commit()
    await db.refresh(document)

    background_tasks.add_task(
        process_document_summary,
        document.id,
    )

    return document


@router.get(
    "/{document_id}/summary",
    response_model=DocumentSummaryResponse,
)
async def get_document_summary(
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

    if document.summary_status != "completed" or not document.ai_summary:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Summary is not ready. "
                f"Current status: {document.summary_status}"
            ),
        )

    return DocumentSummaryResponse(
        document_id=document.id,
        title=document.title,
        summary=document.ai_summary,
        summary_status=document.summary_status,
    )


@router.post(
    "/{document_id}/retry-processing",
    response_model=DocumentResponse,
)
async def retry_document_processing(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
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

    if document.processing_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document is already processing",
        )

    if document.processing_status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document is already processed",
        )

    if document.processing_attempts >= MAX_PROCESSING_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Maximum processing attempts reached",
        )

    storage_root = STORAGE_ROOT.resolve()
    file_path = (storage_root / document.storage_key).resolve()

    if not file_path.is_relative_to(storage_root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage path",
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored PDF not found",
        )

    document.processing_status = "pending"
    document.processing_error = None
    document.extracted_text = None

    await db.commit()
    await db.refresh(document)

    background_tasks.add_task(
        process_document,
        document.id,
    )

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

    storage_root = STORAGE_ROOT.resolve()
    file_path = (storage_root / document.storage_key).resolve()

    if not file_path.is_relative_to(storage_root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage path",
        )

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


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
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


@router.patch(
    "/{document_id}",
    response_model=DocumentResponse,
)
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

    storage_root = STORAGE_ROOT.resolve()
    file_path = (storage_root / document.storage_key).resolve()

    if not file_path.is_relative_to(storage_root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage path",
        )

    await document_repository.delete_document(db, document)

    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        logger.exception(
            "Failed to delete stored file for document %s",
            document_id,
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)