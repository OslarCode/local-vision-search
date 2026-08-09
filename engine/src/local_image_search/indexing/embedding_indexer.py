from __future__ import annotations

import asyncio
from dataclasses import dataclass

import numpy as np

from local_image_search.database.repositories.embeddings import (
    EmbeddingRepository,
    ImageEmbeddingCandidate,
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
        embedding_engine: ClipEmbeddingEngine,
        repository: EmbeddingRepository,
        vector_store: FaissVectorStore,
        embedding_version: str,
        batch_size: int,
    ) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size debe ser positivo.")

        if not embedding_version.strip():
            raise ValueError("embedding_version no puede estar vacío.")

        self._engine = embedding_engine

        self._repository = repository

        self._vector_store = vector_store

        self._embedding_version = embedding_version

        self._batch_size = batch_size

    async def index_pending(
        self,
        *,
        cancel_event: (asyncio.Event | None) = None,
    ) -> EmbeddingIndexSummary:
        indexed = 0
        failed = 0

        while True:
            if self._cancelled(cancel_event):
                break

            candidates = await self._repository.find_pending(
                embedding_version=(self._embedding_version),
                limit=(self._batch_size),
            )

            if not candidates:
                break

            successful_candidates: list[ImageEmbeddingCandidate] = []

            successful_vectors: list[np.ndarray] = []

            for candidate in candidates:
                if self._cancelled(cancel_event):
                    break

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

            if self._cancelled(cancel_event):
                break

            if not successful_candidates:
                break

            vector_ids = await self._resolve_vector_ids(successful_candidates)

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

            if self._cancelled(cancel_event):
                break

            existing_ids = np.asarray(
                [
                    candidate.vector_id
                    for candidate in successful_candidates
                    if (candidate.vector_id is not None)
                ],
                dtype=np.int64,
            )

            # A partir de aquí terminamos siempre
            # el batch. No se comprueba cancelación
            # entre remove/add/save/mark_indexed.
            if existing_ids.size > 0:
                await asyncio.to_thread(
                    self._vector_store.remove,
                    existing_ids,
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

            if self._cancelled(cancel_event):
                break

        return EmbeddingIndexSummary(
            indexed=indexed,
            failed=failed,
        )

    async def _resolve_vector_ids(
        self,
        candidates: list[ImageEmbeddingCandidate],
    ) -> list[int]:
        new_count = sum(1 for candidate in candidates if candidate.vector_id is None)

        new_ids: list[int] = []

        if new_count > 0:
            new_ids = await self._repository.next_vector_ids(new_count)

        new_id_iterator = iter(new_ids)

        resolved: list[int] = []

        for candidate in candidates:
            if candidate.vector_id is not None:
                resolved.append(candidate.vector_id)

            else:
                resolved.append(next(new_id_iterator))

        return resolved

    @staticmethod
    def _cancelled(
        cancel_event: (asyncio.Event | None),
    ) -> bool:
        return cancel_event is not None and cancel_event.is_set()
