from __future__ import annotations

import sqlite3
from pathlib import Path

import faiss
import numpy as np
import pytest

from local_image_search.integrity import (
    VectorIndexRecoveryError,
    VectorIndexRecoveryService,
    VectorIndexStatus,
)

DIMENSIONS = 4


def create_database(
    path: Path,
    images: list[
        tuple[
            str,
            str,
            int | None,
        ]
    ],
) -> None:
    connection = sqlite3.connect(str(path))

    try:
        connection.execute(
            """
            CREATE TABLE images (
                id TEXT PRIMARY KEY,
                absolute_path TEXT NOT NULL,
                status TEXT NOT NULL,
                vector_id INTEGER
            )
            """
        )

        for (
            image_id,
            absolute_path,
            vector_id,
        ) in images:
            connection.execute(
                """
                INSERT INTO images (
                    id,
                    absolute_path,
                    status,
                    vector_id
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    image_id,
                    absolute_path,
                    "indexed",
                    vector_id,
                ),
            )

        connection.commit()

    finally:
        connection.close()


def fake_embedding(
    path: Path,
) -> np.ndarray:
    seed = sum(path.name.encode("utf-8"))

    position = seed % DIMENSIONS

    vector = np.zeros(
        DIMENSIONS,
        dtype=np.float32,
    )

    vector[position] = 1.0

    return vector


def read_index_ids(
    path: Path,
) -> list[int]:
    index = faiss.read_index(str(path))

    return [int(value) for value in faiss.vector_to_array(index.id_map).tolist()]


def test_recovery_creates_missing_index(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    first = tmp_path / "first.jpg"

    second = tmp_path / "second.jpg"

    first.write_bytes(b"first")

    second.write_bytes(b"second")

    create_database(
        database_path,
        [
            (
                "image-1",
                str(first),
                10,
            ),
            (
                "image-2",
                str(second),
                20,
            ),
        ],
    )

    result = VectorIndexRecoveryService(
        database_path=(database_path),
        index_path=index_path,
        dimensions=DIMENSIONS,
        embed_image=(fake_embedding),
    ).recover_if_needed()

    assert result.recovered

    assert result.initial_audit.status is VectorIndexStatus.MISSING

    assert result.final_audit.status is VectorIndexStatus.HEALTHY

    assert result.recovered_vectors == 2

    assert sorted(read_index_ids(index_path)) == [
        10,
        20,
    ]


def test_healthy_index_is_not_rebuilt(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    image = tmp_path / "image.jpg"

    image.write_bytes(b"image")

    create_database(
        database_path,
        [
            (
                "image-1",
                str(image),
                10,
            ),
        ],
    )

    base_index = faiss.IndexFlatIP(DIMENSIONS)

    index = faiss.IndexIDMap2(base_index)

    vector = np.asarray(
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

    ids = np.asarray(
        [
            10,
        ],
        dtype=np.int64,
    )

    index.add_with_ids(
        vector,
        ids,
    )

    faiss.write_index(
        index,
        str(index_path),
    )

    calls = 0

    def embedding(
        path: Path,
    ) -> np.ndarray:
        nonlocal calls

        calls += 1

        return fake_embedding(path)

    result = VectorIndexRecoveryService(
        database_path=(database_path),
        index_path=index_path,
        dimensions=DIMENSIONS,
        embed_image=embedding,
    ).recover_if_needed()

    assert not result.recovered

    assert calls == 0

    assert result.final_audit.status is VectorIndexStatus.HEALTHY


def test_corrupt_index_is_replaced(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    image = tmp_path / "image.jpg"

    image.write_bytes(b"image")

    create_database(
        database_path,
        [
            (
                "image-1",
                str(image),
                50,
            ),
        ],
    )

    index_path.write_bytes(b"corrupted-faiss")

    result = VectorIndexRecoveryService(
        database_path=(database_path),
        index_path=index_path,
        dimensions=DIMENSIONS,
        embed_image=(fake_embedding),
    ).recover_if_needed()

    assert result.recovered

    assert result.initial_audit.status is VectorIndexStatus.CORRUPT

    assert result.final_audit.status is VectorIndexStatus.HEALTHY

    assert result.rebuild is not None

    assert result.rebuild.backup_path is not None

    assert result.rebuild.backup_path.read_bytes() == b"corrupted-faiss"


def test_missing_image_is_detached(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    existing = tmp_path / "existing.jpg"

    missing = tmp_path / "missing.jpg"

    existing.write_bytes(b"existing")

    create_database(
        database_path,
        [
            (
                "image-1",
                str(existing),
                10,
            ),
            (
                "image-2",
                str(missing),
                20,
            ),
        ],
    )

    result = VectorIndexRecoveryService(
        database_path=(database_path),
        index_path=index_path,
        dimensions=DIMENSIONS,
        embed_image=(fake_embedding),
    ).recover_if_needed()

    assert result.recovered

    assert result.skipped_missing_files == (missing,)

    assert read_index_ids(index_path) == [
        10,
    ]

    connection = sqlite3.connect(str(database_path))

    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute(
            """
            SELECT
                status,
                vector_id
            FROM images
            WHERE id = ?
            """,
            ("image-2",),
        ).fetchone()

        assert row is not None

        assert row["vector_id"] is None

        assert row["status"] == "pending"

    finally:
        connection.close()

    assert result.final_audit.status is VectorIndexStatus.HEALTHY


def test_invalid_embedding_aborts_recovery(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "database.sqlite3"

    index_path = tmp_path / "vectors.faiss"

    image = tmp_path / "image.jpg"

    image.write_bytes(b"image")

    create_database(
        database_path,
        [
            (
                "image-1",
                str(image),
                10,
            ),
        ],
    )

    def invalid_embedding(
        _path: Path,
    ) -> np.ndarray:
        return np.asarray(
            [
                1.0,
                2.0,
            ],
            dtype=np.float32,
        )

    service = VectorIndexRecoveryService(
        database_path=(database_path),
        index_path=index_path,
        dimensions=DIMENSIONS,
        embed_image=(invalid_embedding),
    )

    with pytest.raises(
        VectorIndexRecoveryError,
        match="dimensiones",
    ):
        service.recover_if_needed()

    assert not index_path.exists()
