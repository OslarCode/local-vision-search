from __future__ import annotations

import sqlite3
from pathlib import Path

import faiss
import numpy as np

from local_image_search.integrity import (
    VectorIndexAudit,
    VectorIndexStatus,
)

DIMENSIONS = 4


def create_database(
    path: Path,
    vector_ids: list[int],
) -> None:
    connection = sqlite3.connect(str(path))

    try:
        connection.execute(
            """
            CREATE TABLE images (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                vector_id INTEGER
            )
            """
        )

        for position, vector_id in enumerate(vector_ids):
            connection.execute(
                """
                INSERT INTO images (
                    id,
                    status,
                    vector_id
                )
                VALUES (?, ?, ?)
                """,
                (
                    f"image-{position}",
                    "indexed",
                    vector_id,
                ),
            )

        connection.commit()

    finally:
        connection.close()


def create_faiss_index(
    path: Path,
    vector_ids: list[int],
    *,
    dimensions: int = DIMENSIONS,
) -> None:
    base_index = faiss.IndexFlatIP(dimensions)

    index = faiss.IndexIDMap2(base_index)

    if vector_ids:
        vectors = np.zeros(
            (
                len(vector_ids),
                dimensions,
            ),
            dtype=np.float32,
        )

        for position in range(len(vector_ids)):
            vectors[
                position,
                position % dimensions,
            ] = 1.0

        ids = np.asarray(
            vector_ids,
            dtype=np.int64,
        )

        index.add_with_ids(
            vectors,
            ids,
        )

    faiss.write_index(
        index,
        str(path),
    )


def test_healthy_index(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [
            10,
            20,
            30,
        ],
    )

    create_faiss_index(
        index_path,
        [
            10,
            20,
            30,
        ],
    )

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is VectorIndexStatus.HEALTHY

    assert result.healthy

    assert result.database_vector_count == 3

    assert result.faiss_vector_count == 3

    assert result.missing_in_faiss == ()

    assert result.orphaned_in_faiss == ()


def test_missing_faiss_index(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [
            10,
            20,
        ],
    )

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is VectorIndexStatus.MISSING

    assert result.missing_in_faiss == (
        10,
        20,
    )


def test_corrupt_faiss_index(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [
            10,
        ],
    )

    index_path.write_bytes(b"not-a-faiss-index")

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is VectorIndexStatus.CORRUPT


def test_detects_missing_and_orphaned_ids(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [
            10,
            20,
            30,
        ],
    )

    create_faiss_index(
        index_path,
        [
            10,
            30,
            40,
        ],
    )

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is (VectorIndexStatus.DESYNCHRONIZED)

    assert result.missing_in_faiss == (20,)

    assert result.orphaned_in_faiss == (40,)


def test_detects_wrong_dimensions(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [
            10,
        ],
    )

    create_faiss_index(
        index_path,
        [
            10,
        ],
        dimensions=8,
    )

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is (VectorIndexStatus.DESYNCHRONIZED)

    assert result.dimensions == 8


def test_empty_database_without_index_is_healthy(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    create_database(
        database_path,
        [],
    )

    result = VectorIndexAudit(
        database_path=(database_path),
        index_path=index_path,
        expected_dimensions=(DIMENSIONS),
    ).run()

    assert result.status is VectorIndexStatus.HEALTHY

    assert result.healthy
