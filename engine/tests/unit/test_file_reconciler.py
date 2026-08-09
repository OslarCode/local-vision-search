from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import numpy as np
import pytest

from local_image_search.indexing.missing_file_reconciler import (
    MissingFileReconciler,
    TrackedImage,
)


class FakeRepository:
    def __init__(
        self,
        images: list[TrackedImage],
    ) -> None:
        self.images = images

        self.deleted: list[UUID] = []

        self.refreshed: list[UUID] = []

    async def list_tracked_images(
        self,
        folder_id: UUID,
    ) -> list[TrackedImage]:
        del folder_id

        return self.images

    async def mark_deleted(
        self,
        image_ids: list[UUID],
    ) -> None:
        self.deleted.extend(image_ids)

    async def refresh_folder_count(
        self,
        folder_id: UUID,
    ) -> None:
        self.refreshed.append(folder_id)


class FakeVectorStore:
    def __init__(
        self,
    ) -> None:
        self.removed: list[int] = []
        self.save_calls = 0

    def remove(
        self,
        vector_ids: np.ndarray,
    ) -> int:
        values = [int(value) for value in vector_ids.tolist()]

        self.removed.extend(values)

        return len(values)

    def save(
        self,
    ) -> None:
        self.save_calls += 1


@pytest.mark.asyncio
async def test_missing_file_is_removed(
    tmp_path: Path,
) -> None:
    folder_id = uuid4()

    missing_path = tmp_path / "missing.jpg"

    image_id = uuid4()

    repository = FakeRepository(
        [
            TrackedImage(
                image_id=image_id,
                absolute_path=(missing_path),
                vector_id=42,
            )
        ]
    )

    vector_store = FakeVectorStore()

    reconciler = MissingFileReconciler(
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
    )

    result = await reconciler.reconcile(folder_id)

    assert result.checked == 1

    assert result.deleted == 1

    assert result.removed_vectors == 1

    assert vector_store.removed == [
        42,
    ]

    assert vector_store.save_calls == 1

    assert repository.deleted == [
        image_id,
    ]

    assert repository.refreshed == [
        folder_id,
    ]


@pytest.mark.asyncio
async def test_existing_file_is_preserved(
    tmp_path: Path,
) -> None:
    folder_id = uuid4()

    existing_path = tmp_path / "existing.jpg"

    existing_path.write_bytes(b"image")

    image_id = uuid4()

    repository = FakeRepository(
        [
            TrackedImage(
                image_id=image_id,
                absolute_path=(existing_path),
                vector_id=10,
            )
        ]
    )

    vector_store = FakeVectorStore()

    reconciler = MissingFileReconciler(
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
    )

    result = await reconciler.reconcile(folder_id)

    assert result.checked == 1

    assert result.deleted == 0

    assert result.removed_vectors == 0

    assert vector_store.removed == []

    assert vector_store.save_calls == 0

    assert repository.deleted == []


@pytest.mark.asyncio
async def test_missing_unindexed_file_needs_no_faiss_write(
    tmp_path: Path,
) -> None:
    folder_id = uuid4()

    missing_path = tmp_path / "missing.jpg"

    image_id = uuid4()

    repository = FakeRepository(
        [
            TrackedImage(
                image_id=image_id,
                absolute_path=(missing_path),
                vector_id=None,
            )
        ]
    )

    vector_store = FakeVectorStore()

    reconciler = MissingFileReconciler(
        repository=repository,  # type: ignore[arg-type]
        vector_store=vector_store,  # type: ignore[arg-type]
    )

    result = await reconciler.reconcile(folder_id)

    assert result.deleted == 1

    assert result.removed_vectors == 0

    assert vector_store.removed == []

    assert vector_store.save_calls == 0

    assert repository.deleted == [
        image_id,
    ]


def test_permission_error_is_not_treated_as_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = Path("/temporarily/inaccessible.jpg")

    def fail_stat(
        _self: Path,
    ) -> object:
        raise PermissionError("Acceso denegado.")

    monkeypatch.setattr(
        Path,
        "stat",
        fail_stat,
    )

    assert not (MissingFileReconciler._is_missing(path))
