from __future__ import annotations

from pathlib import Path
from uuid import UUID

from local_image_search.database import Database


class PreviewRepository:
    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    async def get_image_path(
        self,
        image_id: UUID,
    ) -> Path | None:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                SELECT absolute_path
                FROM images
                WHERE id = ?
                  AND status IN (
                    'valid',
                    'indexed',
                    'duplicate'
                  )
                LIMIT 1
                """,
                (str(image_id),),
            )

            row = await cursor.fetchone()

        if row is None:
            return None

        return Path(str(row["absolute_path"]))
