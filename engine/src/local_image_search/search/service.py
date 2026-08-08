from __future__ import annotations

import asyncio
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np
from numpy.typing import NDArray

from local_image_search.contracts.schemas import (
    EmbeddingDescriptor,
    ModelKind,
    RuntimeProvider,
    SearchMode,
    SearchQuery,
    SearchResponse,
    SearchResult,
    SimilarityExplanation,
    SimilarityMetric,
)
from local_image_search.database.repositories import (
    ImageRepository,
    StoredImageRecord,
)
from local_image_search.embeddings import (
    ClipEmbeddingEngine,
)
from local_image_search.vector_store import (
    FaissVectorStore,
    VectorSearchMatch,
)

FloatArray = NDArray[np.float32]


def provider_to_contract(
    provider: str,
) -> RuntimeProvider:
    mapping: dict[
        str,
        RuntimeProvider,
    ] = {
        "CPUExecutionProvider": (RuntimeProvider.CPU),
        "CUDAExecutionProvider": (RuntimeProvider.CUDA),
        "CoreMLExecutionProvider": (RuntimeProvider.COREML),
    }

    return mapping.get(
        provider,
        RuntimeProvider.CPU,
    )


class SearchService:
    def __init__(
        self,
        *,
        embedding_engine: (ClipEmbeddingEngine),
        vector_store: FaissVectorStore,
        image_repository: ImageRepository,
        model_version: str,
    ) -> None:
        self._embedding_engine = embedding_engine

        self._vector_store = vector_store

        self._image_repository = image_repository

        self._model_version = model_version

    async def search(
        self,
        query: SearchQuery,
    ) -> SearchResponse:
        started = perf_counter()

        embedding = await self._create_embedding(query)

        vector_count = self._vector_store.count

        if vector_count == 0:
            return self._empty_response(
                query=query,
                started=started,
            )

        candidate_limit = min(
            vector_count,
            max(
                query.limit * 4,
                100,
            ),
        )

        final_results: list[SearchResult] = []

        while True:
            matches = await asyncio.to_thread(
                self._vector_store.search,
                embedding,
                limit=candidate_limit,
            )

            vector_ids = [match.vector_id for match in matches]

            records = await self._image_repository.get_by_vector_ids(
                vector_ids,
                filters=query.filters,
            )

            final_results = self._build_results(
                query=query,
                matches=matches,
                records=records,
            )

            if len(final_results) >= query.limit:
                break

            if candidate_limit >= vector_count:
                break

            candidate_limit = min(
                vector_count,
                candidate_limit * 2,
            )

        final_results = final_results[: query.limit]

        elapsed_ms = (perf_counter() - started) * 1000.0

        return SearchResponse(
            query_id=uuid4(),
            mode=query.mode,
            results=final_results,
            total_candidates=(vector_count),
            returned_results=len(final_results),
            execution_time_ms=(elapsed_ms),
            embedding=(self._embedding_descriptor(query.mode)),
        )

    async def _create_embedding(
        self,
        query: SearchQuery,
    ) -> FloatArray:
        if query.mode is SearchMode.IMAGE:
            if query.image_path is None:
                raise ValueError("Falta image_path.")

            path = Path(query.image_path)

            if not path.is_absolute():
                raise ValueError("image_path debe ser una ruta absoluta.")

            if not path.is_file():
                raise FileNotFoundError(f"No existe: {path}")

            return await asyncio.to_thread(
                self._embedding_engine.embed_image,
                path,
                crop=query.crop,
            )

        if query.text is None:
            raise ValueError("Falta el texto de búsqueda.")

        return await asyncio.to_thread(
            self._embedding_engine.embed_texts,
            [query.text],
        )

    def _build_results(
        self,
        *,
        query: SearchQuery,
        matches: list[VectorSearchMatch],
        records: dict[
            int,
            StoredImageRecord,
        ],
    ) -> list[SearchResult]:
        results: list[SearchResult] = []

        min_similarity = 0.0

        if query.filters is not None and (query.filters.min_similarity is not None):
            min_similarity = query.filters.min_similarity

        for match in matches:
            record = records.get(match.vector_id)

            if record is None:
                continue

            cosine = max(
                -1.0,
                min(
                    1.0,
                    match.similarity,
                ),
            )

            normalized = (cosine + 1.0) / 2.0

            if normalized < min_similarity:
                continue

            results.append(
                SearchResult(
                    rank=(len(results) + 1),
                    image=(record.metadata),
                    similarity=(normalized),
                    distance=(1.0 - cosine),
                    explanation=(
                        SimilarityExplanation(
                            metric=(SimilarityMetric.COSINE),
                            cosine_similarity=(cosine),
                            normalized_score=(normalized),
                            crop_applied=(query.crop is not None),
                            model=(ModelKind.CLIP_VIT_B32),
                            model_version=(self._model_version),
                        )
                    ),
                )
            )

        return results

    def _embedding_descriptor(
        self,
        mode: SearchMode,
    ) -> EmbeddingDescriptor:
        provider = (
            self._embedding_engine.image_provider
            if (mode is SearchMode.IMAGE)
            else (self._embedding_engine.text_provider)
        )

        return EmbeddingDescriptor(
            model=(ModelKind.CLIP_VIT_B32),
            model_version=(self._model_version),
            dimensions=(self._embedding_engine.dimensions),
            normalized=True,
            runtime_provider=(provider_to_contract(provider)),
        )

    def _empty_response(
        self,
        *,
        query: SearchQuery,
        started: float,
    ) -> SearchResponse:
        elapsed_ms = (perf_counter() - started) * 1000.0

        return SearchResponse(
            query_id=uuid4(),
            mode=query.mode,
            results=[],
            total_candidates=0,
            returned_results=0,
            execution_time_ms=(elapsed_ms),
            embedding=(self._embedding_descriptor(query.mode)),
        )
