from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from local_image_search.contracts.schemas import (
    ImageDimensions,
    ImageExtension,
    ImageFormat,
    ImageMetadata,
    ImageStatus,
)
from local_image_search.database import Database


@dataclass(frozen=True, slots=True)
class StoredImageRecord:
    metadata: ImageMetadata
    modified_ns: int


def _row_to_record(row: object) -> StoredImageRecord:
    metadata = ImageMetadata(
        id=UUID(row["id"]),
        folder_id=UUID(row["folder_id"]),
        absolute_path=Path(row["absolute_path"]),
        file_name=row["file_name"],
        extension=ImageExtension(row["extension"]),
        format=ImageFormat(row["format"]),
        mime_type=row["mime_type"],
        dimensions=ImageDimensions(
            width=row["width"],
            height=row["height"],
        ),
        file_size_bytes=row["file_size_bytes"],
        modified_at=datetime.fromisoformat(row["modified_at"]),
        created_at=(datetime.fromisoformat(row["created_at"]) if row["created_at"] else None),
        sha256=row["sha256"],
        status=ImageStatus(row["status"]),
        indexed_at=(datetime.fromisoformat(row["indexed_at"]) if row["indexed_at"] else None),
        embedding_version=row["embedding_version"],
    )

    return StoredImageRecord(
        metadata=metadata,
        modified_ns=row["modified_ns"],
    )


class ImageRepository:
    def __init__(self, database: Database) -> None:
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

    async def find_canonical_by_sha256(
        self,
        sha256: str,
        *,
        excluding_path: Path | None = None,
    ) -> StoredImageRecord | None:
        query = """
            SELECT *
            FROM images
            WHERE sha256 = ?
              AND status IN ('valid', 'indexed')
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
                    discovered_at,
                    updated_at
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(absolute_path)
                DO UPDATE SET
                    folder_id = excluded.folder_id,
                    file_name = excluded.file_name,
                    extension = excluded.extension,
                    format = excluded.format,
                    mime_type = excluded.mime_type,
                    width = excluded.width,
                    height = excluded.height,
                    file_size_bytes = excluded.file_size_bytes,
                    modified_at = excluded.modified_at,
                    modified_ns = excluded.modified_ns,
                    created_at = excluded.created_at,
                    sha256 = excluded.sha256,
                    status = excluded.status,
                    indexed_at = excluded.indexed_at,
                    embedding_version = excluded.embedding_version,
                    updated_at = excluded.updated_at
                """,
                (
                    str(metadata.id),
                    str(metadata.folder_id),
                    str(metadata.absolute_path),
                    metadata.file_name,
                    metadata.extension.value,
                    metadata.format.value,
                    metadata.mime_type,
                    metadata.dimensions.width,
                    metadata.dimensions.height,
                    metadata.file_size_bytes,
                    metadata.modified_at.isoformat(),
                    modified_ns,
                    (metadata.created_at.isoformat() if metadata.created_at else None),
                    metadata.sha256,
                    metadata.status.value,
                    (metadata.indexed_at.isoformat() if metadata.indexed_at else None),
                    metadata.embedding_version,
                    discovered_at.isoformat(),
                    updated_at.isoformat(),
                ),
            )

            await connection.commit()
