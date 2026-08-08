from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from local_image_search.database import (
    Database,
)


@dataclass(
    frozen=True,
    slots=True,
)
class ImageEmbeddingCandidate:
    image_id: UUID
    absolute_path: Path
    vector_id: int | None


class EmbeddingRepository:
    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    async def find_pending(
        self,
        *,
        embedding_version: str,
        limit: int,
    ) -> list[ImageEmbeddingCandidate]:
        if limit <= 0:
            raise ValueError("limit debe ser positivo.")

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                SELECT
                    id,
                    absolute_path,
                    vector_id
                FROM images
                WHERE status = 'valid'
                  AND (
                    embedding_version IS NULL
                    OR embedding_version != ?
                  )
                ORDER BY discovered_at ASC
                LIMIT ?
                """,
                (
                    embedding_version,
                    limit,
                ),
            )

            rows = await cursor.fetchall()

        return [
            ImageEmbeddingCandidate(
                image_id=UUID(row["id"]),
                absolute_path=Path(row["absolute_path"]),
                vector_id=(int(row["vector_id"]) if (row["vector_id"] is not None) else None),
            )
            for row in rows
        ]

    async def next_vector_ids(
        self,
        count: int,
    ) -> list[int]:
        if count <= 0:
            raise ValueError("count debe ser positivo.")

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                SELECT COALESCE(
                    MAX(vector_id),
                    0
                ) AS maximum
                FROM images
                """
            )

            row = await cursor.fetchone()

        maximum = int(row["maximum"]) if row is not None else 0

        return list(
            range(
                maximum + 1,
                maximum + count + 1,
            )
        )

    async def vector_ids_for_folder(
        self,
        folder_id: UUID,
    ) -> list[int]:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                SELECT vector_id
                FROM images
                WHERE folder_id = ?
                  AND vector_id IS NOT NULL
                """,
                (str(folder_id),),
            )

            rows = await cursor.fetchall()

        return [int(row["vector_id"]) for row in rows]

    async def mark_indexed(
        self,
        *,
        image_id: UUID,
        vector_id: int,
        embedding_version: str,
    ) -> None:
        now = datetime.now(UTC)

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                UPDATE images
                SET
                    vector_id = ?,
                    embedding_version = ?,
                    indexed_at = ?,
                    status = 'indexed',
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    vector_id,
                    embedding_version,
                    now.isoformat(),
                    now.isoformat(),
                    str(image_id),
                ),
            )

            if cursor.rowcount != 1:
                raise RuntimeError(f"No se pudo marcar la imagen como indexada: {image_id}")

            await connection.commit()
