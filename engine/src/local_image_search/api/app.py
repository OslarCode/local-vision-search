from __future__ import annotations

import secrets
from collections.abc import (
    AsyncIterator,
)
from contextlib import (
    asynccontextmanager,
)

from fastapi import FastAPI

from local_image_search import (
    __version__,
)
from local_image_search.api.exception_handlers import (
    register_exception_handlers,
)
from local_image_search.api.jobs import (
    IndexingJobManager,
)
from local_image_search.api.routes import (
    folders_router,
    health_router,
    images_router,
    indexing_router,
    search_router,
    system_router,
)
from local_image_search.api.state import (
    ApplicationState,
)
from local_image_search.config import (
    get_settings,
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
from local_image_search.storage import (
    ensure_application_directories,
)
from local_image_search.vector_store import (
    FaissVectorStore,
)


@asynccontextmanager
async def lifespan(
    app: FastAPI,
) -> AsyncIterator[None]:
    settings = get_settings()

    ensure_application_directories(settings)

    database = Database(settings.resolved_database_path)

    await database.initialize()

    folder_repository = FolderRepository(database)

    image_repository = ImageRepository(database)

    embedding_repository = EmbeddingRepository(database)

    embedding_engine = ClipEmbeddingEngine(
        image_model_path=(settings.image_model_path),
        text_model_path=(settings.text_model_path),
        tokenizer_path=(settings.tokenizer_path),
        provider=(settings.runtime_provider),
        embedding_dimensions=(settings.embedding_dimensions),
    )

    vector_store = FaissVectorStore(
        path=(settings.resolved_vector_index_path),
        dimensions=(settings.embedding_dimensions),
    )

    ingestion_coordinator = ImageIngestionCoordinator(
        settings=settings,
        folder_repository=(folder_repository),
        image_repository=(image_repository),
    )

    embedding_indexer = EmbeddingIndexer(
        embedding_engine=(embedding_engine),
        repository=(embedding_repository),
        vector_store=(vector_store),
        embedding_version=(settings.model_version),
        batch_size=(settings.batch_size),
    )

    search_service = SearchService(
        embedding_engine=(embedding_engine),
        vector_store=(vector_store),
        image_repository=(image_repository),
        model_version=(settings.model_version),
    )

    job_manager = IndexingJobManager(
        coordinator=(ingestion_coordinator),
        embedding_indexer=(embedding_indexer),
    )

    api_token = settings.api_token or secrets.token_urlsafe(32)

    app.state.engine = ApplicationState(
        settings=settings,
        api_token=api_token,
        database=database,
        folder_repository=(folder_repository),
        image_repository=(image_repository),
        embedding_repository=(embedding_repository),
        embedding_engine=(embedding_engine),
        vector_store=(vector_store),
        ingestion_coordinator=(ingestion_coordinator),
        embedding_indexer=(embedding_indexer),
        search_service=(search_service),
        job_manager=(job_manager),
    )

    print("Local Vision Search Engine iniciado.")

    print(f"API local: http://{settings.host}:{settings.port}")

    try:
        yield

    finally:
        await job_manager.shutdown()

        app.state.engine = None


def create_app() -> FastAPI:
    app = FastAPI(
        title=("Local Vision Search Engine"),
        description=("API estrictamente local para indexación y búsqueda inversa de imágenes."),
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.include_router(health_router)

    app.include_router(folders_router)

    app.include_router(indexing_router)

    app.include_router(search_router)

    app.include_router(images_router)

    app.include_router(system_router)

    return app


app = create_app()
