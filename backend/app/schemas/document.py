from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    """Public view of a document. The internal storage path is never exposed."""

    id: int
    knowledge_base_id: int
    business_id: int
    original_filename: str
    extension: str
    content_type: str
    file_size: int
    status: str
    error_message: str | None
    char_count: int
    chunk_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChunkResponse(BaseModel):
    id: int
    chunk_index: int
    content: str
    char_count: int

    model_config = ConfigDict(from_attributes=True)
