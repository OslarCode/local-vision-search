from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import numpy as np

from local_image_search.database import (
    Database,
)
from local_image_search.vector_store import (
    FaissVectorStore,
)


@dataclass(
    frozen=True,
    slots=True,
)
class TrackedImage:
    image_id: UUID
    absolute_path: Path
    vector_id: int | None


@dataclass(
    frozen=True,
    slots=True,
)
class MissingFileReconciliationResult:
    checked: int
    deleted: int
    removed_vectors: int


class MissingFileRepository:
    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    async def list_tracked_images(
        self,
        folder_id: UUID,
    ) -> list[TrackedImage]:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT
                        id,
                        absolute_path,
                        vector_id
                    FROM images
                    WHERE folder_id = ?
                      AND status != 'deleted'
                    ORDER BY absolute_path ASC
                    """,
                (str(folder_id),),
            )

            rows = await cursor.fetchall()

        return [
            TrackedImage(
                image_id=UUID(str(row["id"])),
                absolute_path=Path(str(row["absolute_path"])),
                vector_id=(int(row["vector_id"]) if (row["vector_id"] is not None) else None),
            )
            for row in rows
        ]

    async def mark_deleted(
        self,
        image_ids: list[UUID],
    ) -> None:
        if not image_ids:
            return

        now = datetime.now(UTC).isoformat()

        placeholders = ",".join("?" for _ in image_ids)

        parameters: list[object] = [
            now,
            *(str(image_id) for image_id in image_ids),
        ]

        async with self._database.connect() as connection:
            await connection.execute(
                f"""
                UPDATE images
                SET
                    status = 'deleted',
                    vector_id = NULL,
                    embedding_version = NULL,
                    indexed_at = NULL,
                    updated_at = ?
                WHERE id IN ({placeholders})
                """,
                tuple(parameters),
            )

            await connection.commit()

    async def refresh_folder_count(
        self,
        folder_id: UUID,
    ) -> None:
        now = datetime.now(UTC).isoformat()

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT
                        COUNT(*) AS image_count
                    FROM images
                    WHERE folder_id = ?
                      AND status != 'deleted'
                    """,
                (str(folder_id),),
            )

            row = await cursor.fetchone()

            image_count = int(row["image_count"]) if row is not None else 0

            await connection.execute(
                """
                UPDATE indexed_folders
                SET
                    image_count = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    image_count,
                    now,
                    str(folder_id),
                ),
            )

            await connection.commit()


class MissingFileReconciler:
    def __init__(
        self,
        *,
        repository: MissingFileRepository,
        vector_store: FaissVectorStore,
    ) -> None:
        self._repository = repository
        self._vector_store = vector_store

    async def reconcile(
        self,
        folder_id: UUID,
    ) -> MissingFileReconciliationResult:
        tracked = await self._repository.list_tracked_images(folder_id)

        missing: list[TrackedImage] = []

        for image in tracked:
            exists = await asyncio.to_thread(
                self._is_missing,
                image.absolute_path,
            )

            if exists:
                missing.append(image)

        if not missing:
            return MissingFileReconciliationResult(
                checked=len(tracked),
                deleted=0,
                removed_vectors=0,
            )

        vector_ids = np.asarray(
            [image.vector_id for image in missing if (image.vector_id is not None)],
            dtype=np.int64,
        )

        removed_vectors = 0

        if vector_ids.size > 0:
            removed_vectors = await asyncio.to_thread(
                self._vector_store.remove,
                vector_ids,
            )

            await asyncio.to_thread(self._vector_store.save)

        await self._repository.mark_deleted([image.image_id for image in missing])

        await self._repository.refresh_folder_count(folder_id)

        return MissingFileReconciliationResult(
            checked=len(tracked),
            deleted=len(missing),
            removed_vectors=(removed_vectors),
        )

    @staticmethod
    def _is_missing(
        path: Path,
    ) -> bool:
        try:
            path.stat()

        except (
            FileNotFoundError,
            NotADirectoryError,
        ):
            return True

        except (
            PermissionError,
            OSError,
        ):
            # Un archivo temporalmente
            # inaccesible no debe tratarse
            # como eliminado.
            return False

        return False
