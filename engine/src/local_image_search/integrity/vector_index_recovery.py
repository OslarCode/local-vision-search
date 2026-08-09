from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from .vector_index_audit import (
    VectorIndexAudit,
    VectorIndexAuditResult,
    VectorIndexStatus,
)
from .vector_index_rebuilder import (
    VectorIndexRebuilder,
    VectorIndexRebuildResult,
)

ImageEmbeddingFunction = Callable[
    [Path],
    NDArray[np.float32],
]


@dataclass(
    frozen=True,
    slots=True,
)
class RecoverableImage:
    vector_id: int
    absolute_path: Path


@dataclass(
    frozen=True,
    slots=True,
)
class VectorIndexRecoveryResult:
    recovered: bool
    initial_audit: VectorIndexAuditResult
    final_audit: VectorIndexAuditResult
    rebuild: VectorIndexRebuildResult | None
    recovered_vectors: int
    skipped_missing_files: tuple[
        Path,
        ...,
    ]


class VectorIndexRecoveryError(RuntimeError):
    pass


class VectorIndexRecoveryService:
    def __init__(
        self,
        *,
        database_path: Path,
        index_path: Path,
        dimensions: int,
        embed_image: ImageEmbeddingFunction,
    ) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions debe ser superior a cero.")

        self._database_path = database_path

        self._index_path = index_path

        self._dimensions = dimensions

        self._embed_image = embed_image

    def recover_if_needed(
        self,
    ) -> VectorIndexRecoveryResult:
        initial_audit = self._run_audit()

        if initial_audit.status is VectorIndexStatus.HEALTHY:
            return VectorIndexRecoveryResult(
                recovered=False,
                initial_audit=(initial_audit),
                final_audit=(initial_audit),
                rebuild=None,
                recovered_vectors=0,
                skipped_missing_files=(),
            )

        if initial_audit.status is VectorIndexStatus.DATABASE_ERROR:
            raise VectorIndexRecoveryError(
                "SQLite no es válida. "
                "La recuperación automática "
                "se ha cancelado para evitar "
                "pérdida de información."
            )

        images = self._load_recoverable_images()

        vectors: list[NDArray[np.float32]] = []

        vector_ids: list[int] = []

        missing_files: list[Path] = []

        for image in images:
            path = image.absolute_path

            if not path.is_file():
                missing_files.append(path)

                continue

            try:
                embedding = self._embed_image(path)

            except Exception as exc:
                raise (
                    VectorIndexRecoveryError(f"No se pudo regenerar el embedding de {path}.")
                ) from exc

            embedding = self._validate_embedding(
                embedding,
                path=path,
            )

            vector_ids.append(image.vector_id)

            vectors.append(embedding)

        ids_array = np.asarray(
            vector_ids,
            dtype=np.int64,
        )

        if vectors:
            vectors_array = np.stack(
                vectors,
                axis=0,
            ).astype(
                np.float32,
                copy=False,
            )

        else:
            vectors_array = np.empty(
                (
                    0,
                    self._dimensions,
                ),
                dtype=np.float32,
            )

        rebuilder = VectorIndexRebuilder(
            index_path=(self._index_path),
            dimensions=(self._dimensions),
        )

        rebuild = rebuilder.rebuild(
            vector_ids=(ids_array),
            vectors=(vectors_array),
        )

        if missing_files:
            self._detach_missing_vectors(missing_files)

        final_audit = self._run_audit()

        if not final_audit.healthy:
            raise VectorIndexRecoveryError(
                "El índice fue reconstruido, "
                "pero la auditoría final "
                "continúa detectando una "
                "inconsistencia."
            )

        return VectorIndexRecoveryResult(
            recovered=True,
            initial_audit=(initial_audit),
            final_audit=(final_audit),
            rebuild=rebuild,
            recovered_vectors=len(vector_ids),
            skipped_missing_files=tuple(missing_files),
        )

    def _run_audit(
        self,
    ) -> VectorIndexAuditResult:
        return VectorIndexAudit(
            database_path=(self._database_path),
            index_path=(self._index_path),
            expected_dimensions=(self._dimensions),
        ).run()

    def _load_recoverable_images(
        self,
    ) -> list[RecoverableImage]:
        if not self._database_path.is_file():
            raise VectorIndexRecoveryError("La base de datos SQLite no existe.")

        connection = sqlite3.connect(str(self._database_path))

        connection.row_factory = sqlite3.Row

        try:
            columns = self._table_columns(
                connection,
                "images",
            )

            required = {
                "absolute_path",
                "vector_id",
            }

            missing_columns = required - columns

            if missing_columns:
                names = ", ".join(sorted(missing_columns))

                raise (
                    VectorIndexRecoveryError(
                        f"La tabla images no contiene las columnas requeridas: {names}."
                    )
                )

            query = """
                SELECT
                    absolute_path,
                    vector_id
                FROM images
                WHERE vector_id IS NOT NULL
            """

            parameters: tuple[
                object,
                ...,
            ] = ()

            if "status" in columns:
                query += """
                    AND status = ?
                """

                parameters = ("indexed",)

            query += """
                ORDER BY vector_id
            """

            cursor = connection.execute(
                query,
                parameters,
            )

            result: list[RecoverableImage] = []

            seen_ids: set[int] = set()

            for row in cursor.fetchall():
                vector_id = int(row["vector_id"])

                if vector_id in seen_ids:
                    raise (VectorIndexRecoveryError("SQLite contiene vector_id duplicados."))

                absolute_path = Path(str(row["absolute_path"]))

                result.append(
                    RecoverableImage(
                        vector_id=(vector_id),
                        absolute_path=(absolute_path),
                    )
                )

                seen_ids.add(vector_id)

            return result

        except sqlite3.DatabaseError as exc:
            raise (
                VectorIndexRecoveryError("No se pudieron leer las imágenes indexadas desde SQLite.")
            ) from exc

        finally:
            connection.close()

    def _detach_missing_vectors(
        self,
        missing_paths: list[Path],
    ) -> None:
        if not missing_paths:
            return

        connection = sqlite3.connect(str(self._database_path))

        connection.row_factory = sqlite3.Row

        try:
            placeholders = ", ".join("?" for _ in missing_paths)

            parameters = tuple(str(path) for path in missing_paths)

            columns = self._table_columns(
                connection,
                "images",
            )

            assignments = [
                "vector_id = NULL",
            ]

            if "status" in columns:
                assignments.append("status = 'pending'")

            sql = (
                "UPDATE images SET "
                + ", ".join(assignments)
                + " WHERE absolute_path "
                + f"IN ({placeholders})"
            )

            connection.execute(
                sql,
                parameters,
            )

            connection.commit()

        except sqlite3.DatabaseError as exc:
            connection.rollback()

            raise (
                VectorIndexRecoveryError(
                    "No se pudo actualizar el estado de las imágenes que ya no existen."
                )
            ) from exc

        finally:
            connection.close()

    def _validate_embedding(
        self,
        embedding: NDArray[np.float32],
        *,
        path: Path,
    ) -> NDArray[np.float32]:
        array = np.asarray(
            embedding,
            dtype=np.float32,
        )

        if array.ndim == 2:
            if array.shape[0] != 1:
                raise (
                    VectorIndexRecoveryError(
                        f"El embedding generado para {path} tiene un batch inesperado."
                    )
                )

            array = array[0]

        if array.ndim != 1:
            raise VectorIndexRecoveryError(f"El embedding generado para {path} no es un vector.")

        if array.shape[0] != self._dimensions:
            raise VectorIndexRecoveryError(
                "El embedding generado para "
                f"{path} contiene "
                f"{array.shape[0]} dimensiones "
                "en lugar de "
                f"{self._dimensions}."
            )

        if not np.isfinite(array).all():
            raise VectorIndexRecoveryError(
                f"El embedding generado para {path} contiene NaN o valores infinitos."
            )

        norm = float(np.linalg.norm(array))

        if norm <= 0.0:
            raise VectorIndexRecoveryError(f"El embedding generado para {path} tiene norma cero.")

        normalized = array / norm

        return np.asarray(
            normalized,
            dtype=np.float32,
        )

    @staticmethod
    def _table_columns(
        connection: sqlite3.Connection,
        table_name: str,
    ) -> set[str]:
        cursor = connection.execute(f"PRAGMA table_info({table_name})")

        return {str(row["name"]) for row in cursor.fetchall()}
