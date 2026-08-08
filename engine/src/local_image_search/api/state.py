from __future__ import annotations

from dataclasses import dataclass

from local_image_search.api.jobs import (
    IndexingJobManager,
)
from local_image_search.config import (
    EngineSettings,
)
from local_image_search.database import (
    Database,
)
from local_image_search.database.repositories import (
    EmbeddingRepository,
    FolderRepository,
    ImageRepository,
)
from local_image_search.embeddings import (
    ClipEmbeddingEngine,
)
from local_image_search.indexing import (
    EmbeddingIndexer,
    ImageIngestionCoordinator,
)
from local_image_search.search import (
    SearchService,
)
from local_image_search.vector_store import (
    FaissVectorStore,
)


@dataclass(slots=True)
class ApplicationState:
    settings: EngineSettings

    api_token: str

    database: Database

    folder_repository: FolderRepository

    image_repository: ImageRepository

    embedding_repository: EmbeddingRepository

    embedding_engine: ClipEmbeddingEngine

    vector_store: FaissVectorStore

    ingestion_coordinator: ImageIngestionCoordinator

    embedding_indexer: EmbeddingIndexer

    search_service: SearchService

    job_manager: IndexingJobManager
