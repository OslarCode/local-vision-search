from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import faiss
import numpy as np
from numpy.typing import NDArray


@dataclass(
    frozen=True,
    slots=True,
)
class VectorIndexRebuildResult:
    index_path: Path
    backup_path: Path | None
    vector_count: int
    dimensions: int


class VectorIndexRebuildError(RuntimeError):
    pass


class VectorIndexRebuilder:
    def __init__(
        self,
        *,
        index_path: Path,
        dimensions: int,
    ) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions debe ser superior a cero.")

        self._index_path = index_path

        self._dimensions = dimensions

    def rebuild(
        self,
        *,
        vector_ids: NDArray[np.int64],
        vectors: NDArray[np.float32],
    ) -> VectorIndexRebuildResult:
        self._validate_input(
            vector_ids=vector_ids,
            vectors=vectors,
        )

        self._index_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path = self._temporary_path()

        backup_path: Path | None = None

        try:
            new_index = self._build_index(
                vector_ids=vector_ids,
                vectors=vectors,
            )

            faiss.write_index(
                new_index,
                str(temporary_path),
            )

            self._flush_file(temporary_path)

            self._validate_written_index(
                path=temporary_path,
                expected_ids=vector_ids,
            )

            if self._index_path.exists():
                backup_path = self._create_backup()

            os.replace(
                temporary_path,
                self._index_path,
            )

            self._flush_directory(self._index_path.parent)

            self._validate_written_index(
                path=self._index_path,
                expected_ids=vector_ids,
            )

            return VectorIndexRebuildResult(
                index_path=(self._index_path),
                backup_path=(backup_path),
                vector_count=int(vector_ids.shape[0]),
                dimensions=(self._dimensions),
            )

        except Exception as exc:
            if temporary_path.exists():
                temporary_path.unlink(missing_ok=True)

            raise VectorIndexRebuildError("No se pudo reconstruir el índice FAISS.") from exc

    def _build_index(
        self,
        *,
        vector_ids: NDArray[np.int64],
        vectors: NDArray[np.float32],
    ) -> faiss.Index:
        base_index = faiss.IndexFlatIP(self._dimensions)

        index = faiss.IndexIDMap2(base_index)

        if vector_ids.size > 0:
            index.add_with_ids(
                vectors,
                vector_ids,
            )

        return index

    def _validate_input(
        self,
        *,
        vector_ids: NDArray[np.int64],
        vectors: NDArray[np.float32],
    ) -> None:
        if vector_ids.ndim != 1:
            raise ValueError("vector_ids debe tener una sola dimensión.")

        if vectors.ndim != 2:
            raise ValueError("vectors debe ser una matriz bidimensional.")

        if vectors.shape[0] != vector_ids.shape[0]:
            raise ValueError("El número de IDs no coincide con el número de vectores.")

        if vectors.shape[1] != self._dimensions:
            raise ValueError("Los embeddings no tienen las dimensiones esperadas.")

        if vector_ids.dtype != np.int64:
            raise ValueError("vector_ids debe utilizar dtype int64.")

        if vectors.dtype != np.float32:
            raise ValueError("vectors debe utilizar dtype float32.")

        if len(np.unique(vector_ids)) != len(vector_ids):
            raise ValueError("Existen IDs vectoriales duplicados.")

        if not np.isfinite(vectors).all():
            raise ValueError("Los embeddings contienen NaN o valores infinitos.")

    def _validate_written_index(
        self,
        *,
        path: Path,
        expected_ids: NDArray[np.int64],
    ) -> None:
        try:
            index = faiss.read_index(str(path))

        except RuntimeError as exc:
            raise (
                VectorIndexRebuildError("FAISS no puede volver a abrir el índice escrito.")
            ) from exc

        if int(index.d) != self._dimensions:
            raise VectorIndexRebuildError("El índice escrito tiene dimensiones incorrectas.")

        if int(index.ntotal) != int(expected_ids.shape[0]):
            raise VectorIndexRebuildError(
                "El índice escrito contiene un número incorrecto de vectores."
            )

        if not hasattr(
            index,
            "id_map",
        ):
            if expected_ids.size > 0:
                raise VectorIndexRebuildError("El índice escrito no conserva IDs explícitos.")

            return

        stored_ids = np.asarray(
            faiss.vector_to_array(index.id_map),
            dtype=np.int64,
        )

        if not np.array_equal(
            np.sort(stored_ids),
            np.sort(expected_ids),
        ):
            raise VectorIndexRebuildError(
                "Los IDs almacenados en FAISS no coinciden con los esperados."
            )

    def _temporary_path(
        self,
    ) -> Path:
        return self._index_path.with_name(f".{self._index_path.name}.{uuid4().hex}.tmp")

    def _create_backup(
        self,
    ) -> Path:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

        backup_path = self._index_path.with_name(f"{self._index_path.name}.backup-{timestamp}")

        counter = 1

        while backup_path.exists():
            backup_path = self._index_path.with_name(
                f"{self._index_path.name}.backup-{timestamp}-{counter}"
            )

            counter += 1

        shutil.copy2(
            self._index_path,
            backup_path,
        )

        self._flush_file(backup_path)

        return backup_path

    @staticmethod
    def _flush_file(
        path: Path,
    ) -> None:
        with path.open("rb") as file_handle:
            os.fsync(file_handle.fileno())

    @staticmethod
    def _flush_directory(
        path: Path,
    ) -> None:
        try:
            descriptor = os.open(
                path,
                os.O_RDONLY,
            )

        except OSError:
            return

        try:
            os.fsync(descriptor)

        finally:
            os.close(descriptor)
