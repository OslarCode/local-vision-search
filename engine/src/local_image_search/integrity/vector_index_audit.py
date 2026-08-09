from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import faiss
import numpy as np
from numpy.typing import NDArray


class VectorIndexStatus(StrEnum):
    HEALTHY = "healthy"
    MISSING = "missing"
    CORRUPT = "corrupt"
    DESYNCHRONIZED = "desynchronized"
    DATABASE_ERROR = "database_error"


@dataclass(
    frozen=True,
    slots=True,
)
class VectorIndexAuditResult:
    status: VectorIndexStatus

    database_path: Path
    index_path: Path

    database_vector_count: int
    faiss_vector_count: int

    missing_in_faiss: tuple[int, ...]
    orphaned_in_faiss: tuple[int, ...]

    duplicate_database_ids: tuple[int, ...]

    dimensions: int | None

    message: str

    @property
    def healthy(
        self,
    ) -> bool:
        return self.status is VectorIndexStatus.HEALTHY


class VectorIndexAudit:
    def __init__(
        self,
        *,
        database_path: Path,
        index_path: Path,
        expected_dimensions: int,
    ) -> None:
        if expected_dimensions <= 0:
            raise ValueError("expected_dimensions debe ser superior a cero.")

        self._database_path = database_path

        self._index_path = index_path

        self._expected_dimensions = expected_dimensions

    def run(
        self,
    ) -> VectorIndexAuditResult:
        try:
            database_ids = self._load_database_ids()

        except (
            sqlite3.DatabaseError,
            OSError,
            ValueError,
        ) as exc:
            return VectorIndexAuditResult(
                status=(VectorIndexStatus.DATABASE_ERROR),
                database_path=(self._database_path),
                index_path=(self._index_path),
                database_vector_count=0,
                faiss_vector_count=0,
                missing_in_faiss=(),
                orphaned_in_faiss=(),
                duplicate_database_ids=(),
                dimensions=None,
                message=(f"No se pudo auditar SQLite: {exc}"),
            )

        duplicate_database_ids = _find_duplicates(database_ids)

        unique_database_ids = set(database_ids)

        if not self._index_path.is_file():
            if not unique_database_ids:
                return VectorIndexAuditResult(
                    status=(VectorIndexStatus.HEALTHY),
                    database_path=(self._database_path),
                    index_path=(self._index_path),
                    database_vector_count=0,
                    faiss_vector_count=0,
                    missing_in_faiss=(),
                    orphaned_in_faiss=(),
                    duplicate_database_ids=(duplicate_database_ids),
                    dimensions=(self._expected_dimensions),
                    message=("SQLite no contiene vectores y todavía no existe un índice FAISS."),
                )

            return VectorIndexAuditResult(
                status=(VectorIndexStatus.MISSING),
                database_path=(self._database_path),
                index_path=(self._index_path),
                database_vector_count=len(unique_database_ids),
                faiss_vector_count=0,
                missing_in_faiss=tuple(sorted(unique_database_ids)),
                orphaned_in_faiss=(),
                duplicate_database_ids=(duplicate_database_ids),
                dimensions=None,
                message=("SQLite contiene referencias vectoriales pero el índice FAISS no existe."),
            )

        try:
            index = faiss.read_index(str(self._index_path))

            dimensions = int(index.d)

            faiss_ids = _extract_faiss_ids(index)

        except (
            RuntimeError,
            OSError,
            ValueError,
        ) as exc:
            return VectorIndexAuditResult(
                status=(VectorIndexStatus.CORRUPT),
                database_path=(self._database_path),
                index_path=(self._index_path),
                database_vector_count=len(unique_database_ids),
                faiss_vector_count=0,
                missing_in_faiss=tuple(sorted(unique_database_ids)),
                orphaned_in_faiss=(),
                duplicate_database_ids=(duplicate_database_ids),
                dimensions=None,
                message=(f"FAISS no pudo abrir el índice: {exc}"),
            )

        unique_faiss_ids = set(faiss_ids)

        missing_in_faiss = tuple(sorted(unique_database_ids - unique_faiss_ids))

        orphaned_in_faiss = tuple(sorted(unique_faiss_ids - unique_database_ids))

        if dimensions != self._expected_dimensions:
            return VectorIndexAuditResult(
                status=(VectorIndexStatus.DESYNCHRONIZED),
                database_path=(self._database_path),
                index_path=(self._index_path),
                database_vector_count=len(unique_database_ids),
                faiss_vector_count=len(unique_faiss_ids),
                missing_in_faiss=(missing_in_faiss),
                orphaned_in_faiss=(orphaned_in_faiss),
                duplicate_database_ids=(duplicate_database_ids),
                dimensions=dimensions,
                message=(
                    "El índice FAISS tiene "
                    f"{dimensions} dimensiones, "
                    "pero el modelo actual "
                    f"requiere "
                    f"{self._expected_dimensions}."
                ),
            )

        if duplicate_database_ids or missing_in_faiss or orphaned_in_faiss:
            return VectorIndexAuditResult(
                status=(VectorIndexStatus.DESYNCHRONIZED),
                database_path=(self._database_path),
                index_path=(self._index_path),
                database_vector_count=len(unique_database_ids),
                faiss_vector_count=len(unique_faiss_ids),
                missing_in_faiss=(missing_in_faiss),
                orphaned_in_faiss=(orphaned_in_faiss),
                duplicate_database_ids=(duplicate_database_ids),
                dimensions=dimensions,
                message=("SQLite y FAISS no contienen exactamente los mismos IDs vectoriales."),
            )

        return VectorIndexAuditResult(
            status=(VectorIndexStatus.HEALTHY),
            database_path=(self._database_path),
            index_path=(self._index_path),
            database_vector_count=len(unique_database_ids),
            faiss_vector_count=len(unique_faiss_ids),
            missing_in_faiss=(),
            orphaned_in_faiss=(),
            duplicate_database_ids=(),
            dimensions=dimensions,
            message=("SQLite y FAISS son consistentes."),
        )

    def _load_database_ids(
        self,
    ) -> list[int]:
        if not self._database_path.is_file():
            raise FileNotFoundError(f"No existe la base de datos: {self._database_path}")

        connection = sqlite3.connect(str(self._database_path))

        try:
            connection.row_factory = sqlite3.Row

            columns = _table_columns(
                connection,
                "images",
            )

            if not columns:
                raise ValueError("La tabla images no existe.")

            if "vector_id" not in columns:
                raise ValueError("La tabla images no contiene vector_id.")

            status_filter = ""

            parameters: tuple[
                object,
                ...,
            ] = ()

            if "status" in columns:
                status_filter = """
                    AND status = ?
                """

                parameters = ("indexed",)

            cursor = connection.execute(
                f"""
                SELECT vector_id
                FROM images
                WHERE vector_id IS NOT NULL
                {status_filter}
                ORDER BY vector_id
                """,
                parameters,
            )

            result: list[int] = []

            for row in cursor.fetchall():
                vector_id = row["vector_id"]

                if vector_id is None:
                    continue

                result.append(int(vector_id))

            return result

        finally:
            connection.close()


def _table_columns(
    connection: sqlite3.Connection,
    table_name: str,
) -> set[str]:
    cursor = connection.execute(f"PRAGMA table_info({table_name})")

    return {str(row["name"]) for row in cursor.fetchall()}


def _find_duplicates(
    values: list[int],
) -> tuple[int, ...]:
    seen: set[int] = set()

    duplicates: set[int] = set()

    for value in values:
        if value in seen:
            duplicates.add(value)

        seen.add(value)

    return tuple(sorted(duplicates))


def _extract_faiss_ids(
    index: faiss.Index,
) -> list[int]:
    if index.ntotal == 0:
        return []

    if hasattr(
        index,
        "id_map",
    ):
        raw_ids = faiss.vector_to_array(index.id_map)

        typed_ids: NDArray[np.int64] = np.asarray(
            raw_ids,
            dtype=np.int64,
        )

        return [int(value) for value in typed_ids.tolist()]

    return list(range(int(index.ntotal)))
