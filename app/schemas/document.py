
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
    def title_must_not_be_null(cls, value):
        if value is None:
            raise ValueError("Title cannot be null")

        if not value.strip():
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
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
