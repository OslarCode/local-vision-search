from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class ImageExtension(StrEnum):
    JPG = "jpg"
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    GIF = "gif"
    BMP = "bmp"


class ImageFormat(StrEnum):
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    GIF = "gif"
    BMP = "bmp"


class ImageStatus(StrEnum):
    DISCOVERED = "discovered"
    VALID = "valid"
    INDEXED = "indexed"
    DUPLICATE = "duplicate"
    CORRUPT = "corrupt"
    INACCESSIBLE = "inaccessible"
    UNSUPPORTED = "unsupported"
    DELETED = "deleted"


class IndexingState(StrEnum):
    PENDING = "pending"
    SCANNING = "scanning"
    HASHING = "hashing"
    EXTRACTING_METADATA = "extracting_metadata"
    EMBEDDING = "embedding"
    PERSISTING = "persisting"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class SearchMode(StrEnum):
    IMAGE = "image"
    TEXT = "text"


class SimilarityMetric(StrEnum):
    COSINE = "cosine"


class VectorIndexKind(StrEnum):
    FLAT_IP = "flat_ip"
    HNSW_IP = "hnsw_ip"


class ModelKind(StrEnum):
    CLIP_VIT_B32 = "clip_vit_b32"


class RuntimeProvider(StrEnum):
    CPU = "cpu"
    CUDA = "cuda"
    COREML = "coreml"


class SortDirection(StrEnum):
    ASC = "asc"
    DESC = "desc"


class SearchSort(StrEnum):
    SIMILARITY = "similarity"
    MODIFIED_AT = "modified_at"
    FILE_SIZE = "file_size"
    WIDTH = "width"
    HEIGHT = "height"


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "validation_error"

    FILE_NOT_FOUND = "file_not_found"
    DIRECTORY_NOT_FOUND = "directory_not_found"
    PERMISSION_DENIED = "permission_denied"

    UNSUPPORTED_IMAGE = "unsupported_image"
    CORRUPT_IMAGE = "corrupt_image"
    FILE_TOO_LARGE = "file_too_large"

    MODEL_UNAVAILABLE = "model_unavailable"
    MODEL_LOAD_FAILED = "model_load_failed"
    EMBEDDING_FAILED = "embedding_failed"

    INDEX_UNAVAILABLE = "index_unavailable"
    INDEX_CORRUPT = "index_corrupt"

    DATABASE_ERROR = "database_error"
    SEARCH_FAILED = "search_failed"
    INDEXING_FAILED = "indexing_failed"

    JOB_NOT_FOUND = "job_not_found"
    JOB_CANCELLED = "job_cancelled"

    INTERNAL_ERROR = "internal_error"


class ImageDimensions(ApiModel):
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class CropRegion(ApiModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)

    width: int = Field(gt=0)
    height: int = Field(gt=0)


class ImageMetadata(ApiModel):
    id: UUID

    absolute_path: Path
    file_name: str = Field(min_length=1, max_length=1024)

    extension: ImageExtension
    format: ImageFormat

    mime_type: str = Field(min_length=1, max_length=128)

    dimensions: ImageDimensions

    file_size_bytes: int = Field(ge=0)

    modified_at: datetime
    created_at: datetime | None = None

    sha256: str = Field(
        min_length=64,
        max_length=64,
        pattern=r"^[a-f0-9]{64}$",
    )

    status: ImageStatus

    folder_id: UUID

    indexed_at: datetime | None = None

    embedding_version: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
    )

    @field_validator("absolute_path")
    @classmethod
    def validate_absolute_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("absolute_path debe contener una ruta absoluta.")

        return value


class IndexedFolder(ApiModel):
    id: UUID

    absolute_path: Path

    recursive: bool = True
    follow_symlinks: bool = False

    created_at: datetime
    updated_at: datetime

    last_indexed_at: datetime | None = None

    image_count: int = Field(ge=0)

    active: bool = True

    @field_validator("absolute_path")
    @classmethod
    def validate_absolute_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("absolute_path debe contener una ruta absoluta.")

        return value


class EmbeddingDescriptor(ApiModel):
    model: ModelKind = ModelKind.CLIP_VIT_B32

    model_version: str = Field(
        min_length=1,
        max_length=128,
    )

    dimensions: int = Field(default=512, gt=0)

    normalized: bool = True

    runtime_provider: RuntimeProvider


class VectorIndexInfo(ApiModel):
    kind: VectorIndexKind

    metric: SimilarityMetric = SimilarityMetric.COSINE

    dimensions: int = Field(default=512, gt=0)

    total_vectors: int = Field(ge=0)

    trained: bool
    persisted: bool

    index_path: Path

    created_at: datetime
    updated_at: datetime


class SearchFilters(ApiModel):
    folder_ids: list[UUID] | None = None

    min_similarity: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    min_width: int | None = Field(default=None, gt=0)
    max_width: int | None = Field(default=None, gt=0)

    min_height: int | None = Field(default=None, gt=0)
    max_height: int | None = Field(default=None, gt=0)

    min_file_size_bytes: int | None = Field(
        default=None,
        ge=0,
    )

    max_file_size_bytes: int | None = Field(
        default=None,
        ge=0,
    )

    modified_after: datetime | None = None
    modified_before: datetime | None = None

    extensions: list[ImageExtension] | None = None

    @model_validator(mode="after")
    def validate_ranges(self) -> Self:
        if (
            self.min_width is not None
            and self.max_width is not None
            and self.min_width > self.max_width
        ):
            raise ValueError("min_width no puede ser superior a max_width.")

        if (
            self.min_height is not None
            and self.max_height is not None
            and self.min_height > self.max_height
        ):
            raise ValueError("min_height no puede ser superior a max_height.")

        if (
            self.min_file_size_bytes is not None
            and self.max_file_size_bytes is not None
            and self.min_file_size_bytes > self.max_file_size_bytes
        ):
            raise ValueError("min_file_size_bytes no puede ser superior a max_file_size_bytes.")

        if (
            self.modified_after is not None
            and self.modified_before is not None
            and self.modified_after > self.modified_before
        ):
            raise ValueError("modified_after no puede ser posterior a modified_before.")

        return self


class SearchQuery(ApiModel):
    mode: SearchMode

    image_path: Path | None = None

    text: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
    )

    crop: CropRegion | None = None

    limit: int = Field(
        default=50,
        ge=1,
        le=500,
    )

    sort_by: SearchSort = SearchSort.SIMILARITY

    sort_direction: SortDirection = SortDirection.DESC

    filters: SearchFilters | None = None

    @model_validator(mode="after")
    def validate_query_source(self) -> Self:
        if self.mode is SearchMode.IMAGE:
            if self.image_path is None:
                raise ValueError("Una búsqueda de tipo image requiere image_path.")

            if self.text is not None:
                raise ValueError("Una búsqueda de tipo image no puede contener text.")

            if not self.image_path.is_absolute():
                raise ValueError("image_path debe ser una ruta absoluta.")

        if self.mode is SearchMode.TEXT:
            if self.text is None or not self.text.strip():
                raise ValueError("Una búsqueda de tipo text requiere text.")

            if self.image_path is not None:
                raise ValueError("Una búsqueda de tipo text no puede contener image_path.")

            if self.crop is not None:
                raise ValueError(
                    "crop solamente puede utilizarse en búsquedas basadas en imágenes."
                )

        return self


class SimilarityExplanation(ApiModel):
    metric: SimilarityMetric = SimilarityMetric.COSINE

    cosine_similarity: float = Field(
        ge=-1.0,
        le=1.0,
    )

    normalized_score: float = Field(
        ge=0.0,
        le=1.0,
    )

    crop_applied: bool

    model: ModelKind

    model_version: str = Field(
        min_length=1,
        max_length=128,
    )


class SearchResult(ApiModel):
    rank: int = Field(ge=1)

    image: ImageMetadata

    similarity: float = Field(
        ge=0.0,
        le=1.0,
    )

    distance: float = Field(ge=0.0)

    explanation: SimilarityExplanation


class SearchResponse(ApiModel):
    query_id: UUID

    mode: SearchMode

    results: list[SearchResult]

    total_candidates: int = Field(ge=0)

    returned_results: int = Field(ge=0)

    execution_time_ms: float = Field(ge=0.0)

    embedding: EmbeddingDescriptor

    @model_validator(mode="after")
    def validate_result_count(self) -> Self:
        if self.returned_results != len(self.results):
            raise ValueError(
                "returned_results debe coincidir con el número de elementos en results."
            )

        if self.returned_results > self.total_candidates:
            raise ValueError("returned_results no puede superar total_candidates.")

        return self


class IndexFolderRequest(ApiModel):
    folder_path: Path

    recursive: bool = True

    follow_symlinks: bool = False

    force_reindex: bool = False

    @field_validator("folder_path")
    @classmethod
    def validate_folder_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("folder_path debe contener una ruta absoluta.")

        return value


class RemoveFolderRequest(ApiModel):
    folder_id: UUID

    remove_indexed_images: bool = True


class IndexingJob(ApiModel):
    job_id: UUID

    folder_id: UUID

    state: JobState

    created_at: datetime

    started_at: datetime | None = None

    finished_at: datetime | None = None


class IndexingProgress(ApiModel):
    job_id: UUID

    folder_id: UUID

    state: IndexingState

    progress: float = Field(
        ge=0.0,
        le=1.0,
    )

    discovered_files: int = Field(ge=0)

    processed_files: int = Field(ge=0)

    indexed_images: int = Field(ge=0)

    duplicate_images: int = Field(ge=0)

    skipped_images: int = Field(ge=0)

    failed_images: int = Field(ge=0)

    current_path: Path | None = None

    started_at: datetime

    elapsed_seconds: float = Field(ge=0.0)

    @model_validator(mode="after")
    def validate_processed_count(self) -> Self:
        if self.processed_files > self.discovered_files:
            raise ValueError("processed_files no puede superar discovered_files.")

        return self


class IndexingFailure(ApiModel):
    path: Path

    code: ErrorCode

    message: str = Field(
        min_length=1,
        max_length=4000,
    )


class IndexingSummary(ApiModel):
    job_id: UUID

    folder_id: UUID

    state: IndexingState

    discovered_files: int = Field(ge=0)

    indexed_images: int = Field(ge=0)

    updated_images: int = Field(ge=0)

    duplicate_images: int = Field(ge=0)

    skipped_images: int = Field(ge=0)

    failed_images: int = Field(ge=0)

    failures: list[IndexingFailure]

    started_at: datetime

    finished_at: datetime

    elapsed_seconds: float = Field(ge=0.0)

    @model_validator(mode="after")
    def validate_failure_count(self) -> Self:
        if len(self.failures) > self.failed_images:
            raise ValueError("El número de failures no puede superar failed_images.")

        if self.finished_at < self.started_at:
            raise ValueError("finished_at no puede ser anterior a started_at.")

        return self


class DuplicateImage(ApiModel):
    image_id: UUID

    absolute_path: Path


class DuplicateGroup(ApiModel):
    sha256: str = Field(
        min_length=64,
        max_length=64,
        pattern=r"^[a-f0-9]{64}$",
    )

    canonical_image_id: UUID

    duplicates: list[DuplicateImage] = Field(
        min_length=1,
    )


class ModelStatus(ApiModel):
    kind: ModelKind

    version: str = Field(
        min_length=1,
        max_length=128,
    )

    loaded: bool

    dimensions: int = Field(
        default=512,
        gt=0,
    )

    provider: RuntimeProvider

    quantized: bool

    model_path: Path

    memory_usage_bytes: int | None = Field(
        default=None,
        ge=0,
    )


class RuntimeCapabilities(ApiModel):
    available_providers: list[RuntimeProvider] = Field(
        min_length=1,
    )

    selected_provider: RuntimeProvider

    logical_cpu_count: int = Field(ge=1)

    total_memory_bytes: int | None = Field(
        default=None,
        ge=0,
    )

    available_memory_bytes: int | None = Field(
        default=None,
        ge=0,
    )

    @model_validator(mode="after")
    def validate_selected_provider(self) -> Self:
        if self.selected_provider not in self.available_providers:
            raise ValueError("selected_provider debe formar parte de available_providers.")

        return self


class DatabaseStatistics(ApiModel):
    indexed_folders: int = Field(ge=0)

    indexed_images: int = Field(ge=0)

    duplicate_images: int = Field(ge=0)

    corrupt_images: int = Field(ge=0)

    vectors: int = Field(ge=0)

    database_size_bytes: int = Field(ge=0)

    vector_index_size_bytes: int = Field(ge=0)


class ApplicationStatus(ApiModel):
    version: str = Field(
        min_length=1,
        max_length=128,
    )

    ready: bool

    database_ready: bool

    vector_index_ready: bool

    model_ready: bool

    model: ModelStatus | None = None

    runtime: RuntimeCapabilities

    statistics: DatabaseStatistics


class HealthResponse(ApiModel):
    status: str = Field(pattern=r"^(ok|degraded|error)$")

    version: str = Field(
        min_length=1,
        max_length=128,
    )

    timestamp: datetime


class PublicConfiguration(ApiModel):
    embedding_dimensions: int = Field(
        default=512,
        gt=0,
    )

    similarity_metric: SimilarityMetric = SimilarityMetric.COSINE

    vector_index_kind: VectorIndexKind

    batch_size: int = Field(
        ge=1,
        le=1024,
    )

    worker_count: int = Field(
        ge=1,
        le=256,
    )

    max_image_size_bytes: int = Field(gt=0)

    allowed_extensions: list[ImageExtension] = Field(min_length=1)

    thumbnails_enabled: bool

    thumbnail_max_dimension: int = Field(
        ge=64,
        le=4096,
    )


ErrorDetailValue = str | int | float | bool | None


class ApiError(ApiModel):
    code: ErrorCode

    message: str = Field(
        min_length=1,
        max_length=4000,
    )

    details: dict[str, ErrorDetailValue] | None = None

    request_id: UUID | None = None


class ApiErrorResponse(ApiModel):
    error: ApiError
