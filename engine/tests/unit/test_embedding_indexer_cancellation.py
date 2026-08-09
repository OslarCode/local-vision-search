from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest

from local_image_search.indexing.embedding_indexer import (
    EmbeddingIndexer,
)


class FakeRepository:
    def __init__(
        self,
        candidates: list[SimpleNamespace],
    ) -> None:
        self._candidates = candidates
        self._served = False

        self.marked: list[
            tuple[
                object,
                int,
                str,
            ]
        ] = []

    async def find_pending(
        self,
        *,
        embedding_version: str,
        limit: int,
    ) -> list[SimpleNamespace]:
        del embedding_version
        del limit

        if self._served:
            return []

        self._served = True

        return self._candidates

    async def next_vector_ids(
        self,
        count: int,
    ) -> list[int]:
        return list(
            range(
                100,
                100 + count,
            )
        )

    async def mark_indexed(
        self,
        *,
        image_id: object,
        vector_id: int,
        embedding_version: str,
    ) -> None:
        self.marked.append(
            (
                image_id,
                vector_id,
                embedding_version,
            )
        )


class FakeEmbeddingEngine:
    def __init__(
        self,
        *,
        cancel_event: asyncio.Event | None = None,
    ) -> None:
        self.calls = 0

        self._cancel_event = cancel_event

    def embed_images(
        self,
        paths: list[Path],
    ) -> np.ndarray:
        del paths

        self.calls += 1

        if self._cancel_event is not None:
            self._cancel_event.set()

        return np.asarray(
            [
                [
                    1.0,
                    0.0,
                    0.0,
                    0.0,
                ]
            ],
            dtype=np.float32,
        )


class FakeVectorStore:
    def __init__(
        self,
        *,
        cancel_event: asyncio.Event | None = None,
    ) -> None:
        self.add_calls = 0
        self.save_calls = 0

        self.ids: list[int] = []

        self._cancel_event = cancel_event

    def add(
        self,
        vector_ids: np.ndarray,
        vectors: np.ndarray,
    ) -> None:
        del vectors

        self.add_calls += 1

        self.ids.extend(int(value) for value in vector_ids.tolist())

        if self._cancel_event is not None:
            self._cancel_event.set()

    def remove(
        self,
        vector_ids: np.ndarray,
    ) -> int:
        return int(vector_ids.size)

    def save(
        self,
    ) -> None:
        self.save_calls += 1


def create_candidate(
    path: Path,
) -> SimpleNamespace:
    return SimpleNamespace(
        image_id=uuid4(),
        absolute_path=path,
        vector_id=None,
    )


@pytest.mark.asyncio
async def test_cancellation_before_faiss_write_aborts_batch(
    tmp_path: Path,
) -> None:
    cancel_event = asyncio.Event()

    image_path = tmp_path / "image.jpg"

    image_path.write_bytes(b"test")

    candidate = create_candidate(image_path)

    repository = FakeRepository(
        [
            candidate,
        ]
    )

    engine = FakeEmbeddingEngine(
        cancel_event=cancel_event,
    )

    vector_store = FakeVectorStore()

    indexer = EmbeddingIndexer(
        embedding_engine=engine,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
        embedding_version="test-v1",
        batch_size=8,
    )

    summary = await indexer.index_pending(cancel_event=(cancel_event))

    assert cancel_event.is_set()

    assert engine.calls == 1

    assert vector_store.add_calls == 0

    assert vector_store.save_calls == 0

    assert repository.marked == []

    assert summary.indexed == 0


@pytest.mark.asyncio
async def test_cancellation_during_faiss_write_finishes_batch(
    tmp_path: Path,
) -> None:
    cancel_event = asyncio.Event()

    image_path = tmp_path / "image.jpg"

    image_path.write_bytes(b"test")

    candidate = create_candidate(image_path)

    repository = FakeRepository(
        [
            candidate,
        ]
    )

    engine = FakeEmbeddingEngine()

    vector_store = FakeVectorStore(
        cancel_event=cancel_event,
    )

    indexer = EmbeddingIndexer(
        embedding_engine=engine,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
        embedding_version="test-v1",
        batch_size=8,
    )

    summary = await indexer.index_pending(cancel_event=(cancel_event))

    assert cancel_event.is_set()

    assert engine.calls == 1

    assert vector_store.add_calls == 1

    assert vector_store.save_calls == 1

    assert vector_store.ids == [
        100,
    ]

    assert len(repository.marked) == 1

    (
        marked_image_id,
        marked_vector_id,
        marked_version,
    ) = repository.marked[0]

    assert marked_image_id == candidate.image_id

    assert marked_vector_id == 100

    assert marked_version == "test-v1"

    assert summary.indexed == 1
