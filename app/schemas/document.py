from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    original_filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(ge=0)
    description: str | None = None

    model_config = ConfigDict(extra="forbid")


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    description: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Title cannot be null")

        value = value.strip()

        if not value:
            raise ValueError("Title cannot be empty")

        return value


class DocumentResponse(BaseModel):
    id: UUID
    title: str
    original_filename: str
    storage_key: str
    content_type: str
    size_bytes: int
    description: str | None

    processing_status: str
    processing_attempts: int
    processing_error: str | None

    ai_summary: str | None
    summary_status: str
    summary_attempts: int
    summary_error: str | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentContentResponse(BaseModel):
    document_id: UUID
    title: str
    content: str


class DocumentSummaryResponse(BaseModel):
    document_id: UUID
    title: str
    summary: str
    summary_status: str