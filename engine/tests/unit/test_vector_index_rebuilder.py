from __future__ import annotations

from pathlib import Path

import faiss
import numpy as np
import pytest

from local_image_search.integrity import (
    VectorIndexRebuilder,
    VectorIndexRebuildError,
)

DIMENSIONS = 4


def create_vectors() -> tuple[
    np.ndarray,
    np.ndarray,
]:
    ids = np.asarray(
        [
            10,
            20,
            30,
        ],
        dtype=np.int64,
    )

    vectors = np.asarray(
        [
            [
                1.0,
                0.0,
                0.0,
                0.0,
            ],
            [
                0.0,
                1.0,
                0.0,
                0.0,
            ],
            [
                0.0,
                0.0,
                1.0,
                0.0,
            ],
        ],
        dtype=np.float32,
    )

    return (
        ids,
        vectors,
    )


def read_ids(
    path: Path,
) -> list[int]:
    index = faiss.read_index(str(path))

    raw = faiss.vector_to_array(index.id_map)

    return [int(value) for value in raw.tolist()]


def test_rebuild_creates_new_index(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    ids, vectors = create_vectors()

    result = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    ).rebuild(
        vector_ids=ids,
        vectors=vectors,
    )

    assert index_path.is_file()

    assert result.vector_count == 3

    assert result.dimensions == DIMENSIONS

    assert result.backup_path is None

    assert sorted(read_ids(index_path)) == [
        10,
        20,
        30,
    ]


def test_rebuild_creates_backup(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    old_index = faiss.IndexIDMap2(faiss.IndexFlatIP(DIMENSIONS))

    old_vectors = np.asarray(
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

    old_ids = np.asarray(
        [
            999,
        ],
        dtype=np.int64,
    )

    old_index.add_with_ids(
        old_vectors,
        old_ids,
    )

    faiss.write_index(
        old_index,
        str(index_path),
    )

    ids, vectors = create_vectors()

    result = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    ).rebuild(
        vector_ids=ids,
        vectors=vectors,
    )

    assert result.backup_path is not None

    assert result.backup_path.is_file()

    assert read_ids(result.backup_path) == [
        999,
    ]

    assert sorted(read_ids(index_path)) == [
        10,
        20,
        30,
    ]


def test_rebuild_rejects_duplicate_ids(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    ids = np.asarray(
        [
            10,
            10,
        ],
        dtype=np.int64,
    )

    vectors = np.zeros(
        (
            2,
            DIMENSIONS,
        ),
        dtype=np.float32,
    )

    rebuilder = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    )

    with pytest.raises(
        ValueError,
        match="duplicados",
    ):
        rebuilder.rebuild(
            vector_ids=ids,
            vectors=vectors,
        )


def test_rebuild_rejects_wrong_dimensions(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    ids = np.asarray(
        [
            10,
        ],
        dtype=np.int64,
    )

    vectors = np.zeros(
        (
            1,
            8,
        ),
        dtype=np.float32,
    )

    rebuilder = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    )

    with pytest.raises(
        ValueError,
        match="dimensiones",
    ):
        rebuilder.rebuild(
            vector_ids=ids,
            vectors=vectors,
        )


def test_rebuild_rejects_non_finite_vectors(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    ids = np.asarray(
        [
            10,
        ],
        dtype=np.int64,
    )

    vectors = np.asarray(
        [
            [
                float("nan"),
                0.0,
                0.0,
                0.0,
            ]
        ],
        dtype=np.float32,
    )

    rebuilder = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    )

    with pytest.raises(
        ValueError,
        match="NaN",
    ):
        rebuilder.rebuild(
            vector_ids=ids,
            vectors=vectors,
        )


def test_failed_rebuild_does_not_remove_existing_index(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    old_index = faiss.IndexIDMap2(faiss.IndexFlatIP(DIMENSIONS))

    old_vectors = np.asarray(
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

    old_ids = np.asarray(
        [
            777,
        ],
        dtype=np.int64,
    )

    old_index.add_with_ids(
        old_vectors,
        old_ids,
    )

    faiss.write_index(
        old_index,
        str(index_path),
    )

    ids, vectors = create_vectors()

    rebuilder = VectorIndexRebuilder(
        index_path=index_path,
        dimensions=DIMENSIONS,
    )

    def fail_validation(
        *,
        path: Path,
        expected_ids: np.ndarray,
    ) -> None:
        raise VectorIndexRebuildError("Fallo simulado.")

    monkeypatch.setattr(
        rebuilder,
        "_validate_written_index",
        fail_validation,
    )

    with pytest.raises(VectorIndexRebuildError):
        rebuilder.rebuild(
            vector_ids=ids,
            vectors=vectors,
        )

    assert index_path.is_file()

    assert read_ids(index_path) == [
        777,
    ]
