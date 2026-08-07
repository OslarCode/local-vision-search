from __future__ import annotations

from pathlib import Path

import aiosqlite

from local_image_search.database.schema import (
    DATABASE_SCHEMA,
)


class Database:
    def __init__(
        self,
        path: Path,
    ) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    async def initialize(self) -> None:
        try:
            self._path.parent.mkdir(
                parents=True,
                exist_ok=True,
                mode=0o700,
            )

        except OSError as exc:
            raise OSError(
                f"No se pudo crear el directorio de la base de datos {self._path.parent}: {exc}"
            ) from exc

        async with self.connect() as connection:
            await connection.executescript(DATABASE_SCHEMA)

            await self._apply_migrations(connection)

            await connection.commit()

    def connect(
        self,
    ) -> aiosqlite.Connection:
        connection = aiosqlite.connect(
            self._path,
            timeout=5.0,
        )

        connection.row_factory = aiosqlite.Row

        return _ConfiguredConnection(connection)

    async def _apply_migrations(
        self,
        connection: (aiosqlite.Connection),
    ) -> None:
        cursor = await connection.execute("PRAGMA table_info(images);")

        rows = await cursor.fetchall()

        columns = {str(row["name"]) for row in rows}

        if "vector_id" not in columns:
            await connection.execute(
                """
                ALTER TABLE images
                ADD COLUMN
                vector_id INTEGER
                """
            )

        await connection.execute(
            """
            CREATE UNIQUE INDEX
            IF NOT EXISTS
            idx_images_vector_id
            ON images(vector_id)
            WHERE vector_id IS NOT NULL
            """
        )


class _ConfiguredConnection:
    def __init__(
        self,
        connection: (aiosqlite.Connection),
    ) -> None:
        self._connection = connection

    async def __aenter__(
        self,
    ) -> aiosqlite.Connection:
        connection = await self._connection.__aenter__()

        await connection.execute("PRAGMA foreign_keys = ON;")

        await connection.execute("PRAGMA journal_mode = WAL;")

        await connection.execute("PRAGMA synchronous = NORMAL;")

        await connection.execute("PRAGMA busy_timeout = 5000;")

        return connection

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        await self._connection.__aexit__(
            exc_type,
            exc_value,
            traceback,
        )
