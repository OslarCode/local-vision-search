from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

import aiosqlite

from local_image_search.contracts.schemas import (
    ImageDimensions,
    ImageExtension,
    ImageFormat,
    ImageMetadata,
    ImageStatus,
    SearchFilters,
)
from local_image_search.database import (
    Database,
)


@dataclass(
    frozen=True,
    slots=True,
)
class StoredImageRecord:
    metadata: ImageMetadata
    modified_ns: int
    vector_id: int | None


def _row_to_record(
    row: aiosqlite.Row,
) -> StoredImageRecord:
    metadata = ImageMetadata(
        id=UUID(str(row["id"])),
        folder_id=UUID(str(row["folder_id"])),
        absolute_path=Path(str(row["absolute_path"])),
        file_name=str(row["file_name"]),
        extension=ImageExtension(str(row["extension"])),
        format=ImageFormat(str(row["format"])),
        mime_type=str(row["mime_type"]),
        dimensions=ImageDimensions(
            width=int(row["width"]),
            height=int(row["height"]),
        ),
        file_size_bytes=int(row["file_size_bytes"]),
        modified_at=(datetime.fromisoformat(str(row["modified_at"]))),
        created_at=(
            datetime.fromisoformat(str(row["created_at"]))
            if (row["created_at"] is not None)
            else None
        ),
        sha256=str(row["sha256"]),
        status=ImageStatus(str(row["status"])),
        indexed_at=(
            datetime.fromisoformat(str(row["indexed_at"]))
            if (row["indexed_at"] is not None)
            else None
        ),
        embedding_version=(
            str(row["embedding_version"]) if (row["embedding_version"] is not None) else None
        ),
    )

    return StoredImageRecord(
        metadata=metadata,
        modified_ns=int(row["modified_ns"]),
        vector_id=(int(row["vector_id"]) if (row["vector_id"] is not None) else None),
    )


class ImageRepository:
    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    async def get_by_path(
        self,
        absolute_path: Path,
    ) -> StoredImageRecord | None:
        async with self._database.connect() as connection:
            cursor = await connection.execute(
                """
                    SELECT *
                    FROM images
                    WHERE absolute_path = ?
                    """,
                (str(absolute_path),),
            )

            row = await cursor.fetchone()

        if row is None:
            return None

        return _row_to_record(row)

    async def get_by_vector_ids(
        self,
        vector_ids: list[int],
        *,
        filters: SearchFilters | None,
    ) -> dict[
        int,
        StoredImageRecord,
    ]:
        if not vector_ids:
            return {}

        placeholders = ",".join("?" for _ in vector_ids)

        query = f"SELECT * FROM images WHERE vector_id IN ({placeholders}) AND status = 'indexed'"

        parameters: list[object] = [*vector_ids]

        if filters is not None:
            if filters.folder_ids:
                folder_placeholders = ",".join("?" for _ in (filters.folder_ids))

                query += f" AND folder_id IN ({folder_placeholders})"

                parameters.extend(str(folder_id) for folder_id in filters.folder_ids)

            if filters.min_width is not None:
                query += " AND width >= ?"

                parameters.append(filters.min_width)

            if filters.max_width is not None:
                query += " AND width <= ?"

                parameters.append(filters.max_width)

            if filters.min_height is not None:
                query += " AND height >= ?"

                parameters.append(filters.min_height)

            if filters.max_height is not None:
                query += " AND height <= ?"

                parameters.append(filters.max_height)

            if filters.min_file_size_bytes is not None:
                query += " AND file_size_bytes >= ?"

                parameters.append(filters.min_file_size_bytes)

            if filters.max_file_size_bytes is not None:
                query += " AND file_size_bytes <= ?"

                parameters.append(filters.max_file_size_bytes)

            if filters.modified_after is not None:
                query += " AND modified_at >= ?"

                parameters.append(filters.modified_after.isoformat())

            if filters.modified_before is not None:
                query += " AND modified_at <= ?"

                parameters.append(filters.modified_before.isoformat())

            if filters.extensions:
                extension_placeholders = ",".join("?" for _ in (filters.extensions))

                query += f" AND extension IN ({extension_placeholders})"

                parameters.extend(extension.value for extension in filters.extensions)

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                query,
                tuple(parameters),
            )

            rows = await cursor.fetchall()

        records: dict[
            int,
            StoredImageRecord,
        ] = {}

        for row in rows:
            record = _row_to_record(row)

            if record.vector_id is not None:
                records[record.vector_id] = record

        return records

    async def find_canonical_by_sha256(
        self,
        sha256: str,
        *,
        excluding_path: (Path | None) = None,
    ) -> StoredImageRecord | None:
        query = """
            SELECT *
            FROM images
            WHERE sha256 = ?
              AND status IN (
                'valid',
                'indexed'
              )
        """

        parameters: list[object] = [sha256]

        if excluding_path is not None:
            query += " AND absolute_path != ?"

            parameters.append(str(excluding_path))

        query += """
            ORDER BY discovered_at ASC
            LIMIT 1
        """

        async with self._database.connect() as connection:
            cursor = await connection.execute(
                query,
                tuple(parameters),
            )

            row = await cursor.fetchone()

        if row is None:
            return None

        return _row_to_record(row)

    async def upsert(
        self,
        metadata: ImageMetadata,
        *,
        modified_ns: int,
        discovered_at: datetime,
        updated_at: datetime,
    ) -> None:
        async with self._database.connect() as connection:
            await connection.execute(
                """
                INSERT INTO images (
                    id,
                    folder_id,
                    absolute_path,
                    file_name,
                    extension,
                    format,
                    mime_type,
                    width,
                    height,
                    file_size_bytes,
                    modified_at,
                    modified_ns,
                    created_at,
                    sha256,
                    status,
                    indexed_at,
                    embedding_version,
                    vector_id,
                    discovered_at,
                    updated_at
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?
                )
                ON CONFLICT(
                    absolute_path
                )
                DO UPDATE SET
                    folder_id =
                        excluded.folder_id,
                    file_name =
                        excluded.file_name,
                    extension =
                        excluded.extension,
                    format =
                        excluded.format,
                    mime_type =
                        excluded.mime_type,
                    width =
                        excluded.width,
                    height =
                        excluded.height,
                    file_size_bytes =
                        excluded.file_size_bytes,
                    modified_at =
                        excluded.modified_at,
                    modified_ns =
                        excluded.modified_ns,
                    created_at =
                        excluded.created_at,
                    sha256 =
                        excluded.sha256,
                    status =
                        excluded.status,
                    indexed_at =
                        excluded.indexed_at,
                    embedding_version =
                        excluded.embedding_version,
                    updated_at =
                        excluded.updated_at
                """,
                (
                    str(metadata.id),
                    str(metadata.folder_id),
                    str(metadata.absolute_path),
                    metadata.file_name,
                    (metadata.extension.value),
                    (metadata.format.value),
                    metadata.mime_type,
                    (metadata.dimensions.width),
                    (metadata.dimensions.height),
                    (metadata.file_size_bytes),
                    (metadata.modified_at.isoformat()),
                    modified_ns,
                    (
                        metadata.created_at.isoformat()
                        if (metadata.created_at is not None)
                        else None
                    ),
                    metadata.sha256,
                    (metadata.status.value),
                    (
                        metadata.indexed_at.isoformat()
                        if (metadata.indexed_at is not None)
                        else None
                    ),
                    (metadata.embedding_version),
                    None,
                    discovered_at.isoformat(),
                    updated_at.isoformat(),
                ),
            )

            await connection.commit()
