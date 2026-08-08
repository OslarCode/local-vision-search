from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from local_image_search.contracts.schemas import (
    ApiModel,
    IndexedFolder,
    IndexingProgress,
    IndexingState,
    IndexingSummary,
    JobState,
)


class FolderListResponse(ApiModel):
    folders: list[IndexedFolder]


class DeleteFolderResponse(ApiModel):
    folder_id: UUID
    removed_vectors: int
    deleted: bool


class IndexingJobResponse(ApiModel):
    job_id: UUID
    state: JobState
    created_at: datetime
    progress: IndexingProgress | None
    summary: IndexingSummary | None
    error: str | None


class CancelIndexingResponse(ApiModel):
    job_id: UUID
    state: IndexingState
    cancellation_requested: bool


class EngineHealthResponse(ApiModel):
    status: str = Field(pattern="^(ok|degraded|error)$")
    version: str
    model_loaded: bool
    vector_count: int
    database_ready: bool
