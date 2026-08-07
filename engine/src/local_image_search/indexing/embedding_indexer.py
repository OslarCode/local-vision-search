from __future__ import annotations

import asyncio
from dataclasses import dataclass

import numpy as np

from local_image_search.database.repositories.embeddings import (
    EmbeddingRepository,
)
from local_image_search.embeddings import (
    ClipEmbeddingEngine,
)
from local_image_search.vector_store import (
    FaissVectorStore,
)


@dataclass(
    frozen=True,
    slots=True,
)
class EmbeddingIndexSummary:
    indexed: int
    failed: int


class EmbeddingIndexer:
    def __init__(
        self,
        *,
        embedding_engine: (ClipEmbeddingEngine),
        repository: (EmbeddingRepository),
        vector_store: (FaissVectorStore),
        embedding_version: str,
        batch_size: int,
    ) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size debe ser positivo.")

        if not (embedding_version.strip()):
            raise ValueError("embedding_version no puede estar vacío.")

        self._engine = embedding_engine

        self._repository = repository

        self._vector_store = vector_store

        self._embedding_version = embedding_version

        self._batch_size = batch_size

    async def index_pending(
        self,
    ) -> EmbeddingIndexSummary:
        indexed = 0
        failed = 0

        while True:
            candidates = await self._repository.find_pending(
                embedding_version=(self._embedding_version),
                limit=self._batch_size,
            )

            if not candidates:
                break

            successful_candidates = []
            successful_vectors = []

            for candidate in candidates:
                try:
                    vector = await asyncio.to_thread(
                        self._engine.embed_images,
                        [candidate.absolute_path],
                    )

                except (
                    OSError,
                    ValueError,
                    RuntimeError,
                ):
                    failed += 1
                    continue

                successful_candidates.append(candidate)

                successful_vectors.append(vector[0])

            if not successful_candidates:
                break

            vector_ids = await self._repository.next_vector_ids(len(successful_candidates))

            embeddings = np.stack(
                successful_vectors,
                axis=0,
            ).astype(
                np.float32,
                copy=False,
            )

            ids_array = np.asarray(
                vector_ids,
                dtype=np.int64,
            )

            await asyncio.to_thread(
                self._vector_store.add,
                ids_array,
                embeddings,
            )

            await asyncio.to_thread(self._vector_store.save)

            for (
                candidate,
                vector_id,
            ) in zip(
                successful_candidates,
                vector_ids,
                strict=True,
            ):
                await self._repository.mark_indexed(
                    image_id=(candidate.image_id),
                    vector_id=(vector_id),
                    embedding_version=(self._embedding_version),
                )

                indexed += 1

        return EmbeddingIndexSummary(
            indexed=indexed,
            failed=failed,
        )
