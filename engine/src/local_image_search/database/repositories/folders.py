from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import aiosqlite

from local_image_search.contracts.schemas import (
    IndexedFolder,
)
from local_image_search.database import (
    Database,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _row_to_folder(
    row: aiosqlite.Row,
) -> IndexedFolder:
    return IndexedFolder(
        id=UUID(str(row["id"])),
        absolute_path=Path(str(row["absolute_path"])),
        recursive=bool(row["recursive"]),
        follow_symlinks=bool(row["follow_symlinks"]),
        created_at=(datetime.fromisoformat(str(row["created_at"]))),
        updated_at=(datetime.fromisoformat(str(row["updated_at"]))),
        last_indexed_at=(
            datetime.fromisoformat(str(row["last_indexed_at"]))
            if (row["last_indexed_at"] is not None)
            else None
        ),
        image_count=int(row["image_count"]),
        active=bool(row["active"]),
    )


class FolderRepository:
    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    async def list_all(
        self,
    ) -> list[IndexedFolder]:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT
                        id,
                        absolute_path,
                        recursive,
                        follow_symlinks,
                        created_at,
                        updated_at,
                        last_indexed_at,
                        image_count,
                        active
                    FROM indexed_folders
                    ORDER BY
                        absolute_path ASC
                    """
            )

            rows = await cursor.fetchall()

        return [_row_to_folder(row) for row in rows]

    async def get(
        self,
        folder_id: UUID,
    ) -> IndexedFolder | None:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT
                        id,
                        absolute_path,
                        recursive,
                        follow_symlinks,
                        created_at,
                        updated_at,
                        last_indexed_at,
                        image_count,
                        active
                    FROM indexed_folders
                    WHERE id = ?
                    """,
                (str(folder_id),),
            )

            row = await cursor.fetchone()

        if row is None:
            return None

        return _row_to_folder(row)

    async def upsert(
        self,
        *,
        absolute_path: Path,
        recursive: bool,
        follow_symlinks: bool,
    ) -> IndexedFolder:
        normalized_path = str(absolute_path.resolve(strict=True))

        now = utc_now()

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT
                        id,
                        absolute_path,
                        recursive,
                        follow_symlinks,
                        created_at,
                        updated_at,
                        last_indexed_at,
                        image_count,
                        active
                    FROM indexed_folders
                    WHERE absolute_path = ?
                    """,
                (normalized_path,),
            )

            row = await cursor.fetchone()

            if row is None:
                folder_id = uuid4()

                await connection.execute(
                    """
                    INSERT INTO
                    indexed_folders (
                        id,
                        absolute_path,
                        recursive,
                        follow_symlinks,
                        created_at,
                        updated_at,
                        last_indexed_at,
                        image_count,
                        active
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?,
                        NULL, 0, 1
                    )
                    """,
                    (
                        str(folder_id),
                        normalized_path,
                        int(recursive),
                        int(follow_symlinks),
                        now.isoformat(),
                        now.isoformat(),
                    ),
                )

                await connection.commit()

                return IndexedFolder(
                    id=folder_id,
                    absolute_path=Path(normalized_path),
                    recursive=recursive,
                    follow_symlinks=(follow_symlinks),
                    created_at=now,
                    updated_at=now,
                    last_indexed_at=None,
                    image_count=0,
                    active=True,
                )

            folder_id = UUID(str(row["id"]))

            await connection.execute(
                """
                UPDATE indexed_folders
                SET
                    recursive = ?,
                    follow_symlinks = ?,
                    updated_at = ?,
                    active = 1
                WHERE id = ?
                """,
                (
                    int(recursive),
                    int(follow_symlinks),
                    now.isoformat(),
                    str(folder_id),
                ),
            )

            await connection.commit()

            return IndexedFolder(
                id=folder_id,
                absolute_path=Path(str(row["absolute_path"])),
                recursive=recursive,
                follow_symlinks=(follow_symlinks),
                created_at=(datetime.fromisoformat(str(row["created_at"]))),
                updated_at=now,
                last_indexed_at=(
                    datetime.fromisoformat(str(row["last_indexed_at"]))
                    if (row["last_indexed_at"] is not None)
                    else None
                ),
                image_count=int(row["image_count"]),
                active=True,
            )

    async def complete_indexing(
        self,
        folder_id: UUID,
    ) -> None:
        now = utc_now()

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
                    last_indexed_at = ?,
                    updated_at = ?,
                    image_count = ?
                WHERE id = ?
                """,
                (
                    now.isoformat(),
                    now.isoformat(),
                    image_count,
                    str(folder_id),
                ),
            )

            await connection.commit()

    async def delete(
        self,
        folder_id: UUID,
    ) -> bool:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    DELETE FROM
                        indexed_folders
                    WHERE id = ?
                    """,
                (str(folder_id),),
            )

            await connection.commit()

            return cursor.rowcount == 1
