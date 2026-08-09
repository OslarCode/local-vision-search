from __future__ import annotations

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
        candidate: SimpleNamespace,
    ) -> None:
        self._candidate = candidate
        self._served = False

        self.next_id_calls = 0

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

        return [self._candidate]

    async def next_vector_ids(
        self,
        count: int,
    ) -> list[int]:
        self.next_id_calls += 1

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
    def embed_images(
        self,
        paths: list[Path],
    ) -> np.ndarray:
        del paths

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
    ) -> None:
        self.removed: list[int] = []
        self.added: list[int] = []
        self.save_calls = 0

    def remove(
        self,
        vector_ids: np.ndarray,
    ) -> int:
        values = [int(value) for value in vector_ids.tolist()]

        self.removed.extend(values)

        return len(values)

    def add(
        self,
        vector_ids: np.ndarray,
        vectors: np.ndarray,
    ) -> None:
        del vectors

        self.added.extend(int(value) for value in vector_ids.tolist())

    def save(
        self,
    ) -> None:
        self.save_calls += 1


@pytest.mark.asyncio
async def test_modified_image_reuses_existing_vector_id(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "modified.jpg"

    image_path.write_bytes(b"modified")

    image_id = uuid4()

    candidate = SimpleNamespace(
        image_id=image_id,
        absolute_path=image_path,
        vector_id=37,
    )

    repository = FakeRepository(candidate)

    engine = FakeEmbeddingEngine()

    vector_store = FakeVectorStore()

    indexer = EmbeddingIndexer(
        embedding_engine=engine,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
        embedding_version="test-v2",
        batch_size=8,
    )

    summary = await indexer.index_pending()

    assert repository.next_id_calls == 0

    assert vector_store.removed == [
        37,
    ]

    assert vector_store.added == [
        37,
    ]

    assert vector_store.save_calls == 1

    assert repository.marked == [
        (
            image_id,
            37,
            "test-v2",
        )
    ]

    assert summary.indexed == 1


@pytest.mark.asyncio
async def test_new_image_receives_new_vector_id(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "new.jpg"

    image_path.write_bytes(b"new")

    image_id = uuid4()

    candidate = SimpleNamespace(
        image_id=image_id,
        absolute_path=image_path,
        vector_id=None,
    )

    repository = FakeRepository(candidate)

    engine = FakeEmbeddingEngine()

    vector_store = FakeVectorStore()

    indexer = EmbeddingIndexer(
        embedding_engine=engine,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
        embedding_version="test-v2",
        batch_size=8,
    )

    summary = await indexer.index_pending()

    assert repository.next_id_calls == 1

    assert vector_store.removed == []

    assert vector_store.added == [
        100,
    ]

    assert repository.marked == [
        (
            image_id,
            100,
            "test-v2",
        )
    ]

    assert summary.indexed == 1
