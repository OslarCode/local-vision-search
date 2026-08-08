from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from numpy.typing import NDArray

from local_image_search.vector_store.persistence import (
    save_faiss_index_atomic,
)

FloatArray = NDArray[np.float32]
Int64Array = NDArray[np.int64]


@dataclass(
    frozen=True,
    slots=True,
)
class VectorSearchMatch:
    vector_id: int
    similarity: float


class FaissVectorStore:
    def __init__(
        self,
        *,
        path: Path,
        dimensions: int,
    ) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions debe ser positivo.")

        self._path = path

        self._dimensions = dimensions

        self._lock = threading.RLock()

        self._index = self._load_or_create()

    @property
    def dimensions(self) -> int:
        return self._dimensions

    @property
    def count(self) -> int:
        with self._lock:
            return int(self._index.ntotal)

    def add(
        self,
        vector_ids: Int64Array,
        vectors: FloatArray,
    ) -> None:
        ids = np.asarray(
            vector_ids,
            dtype=np.int64,
        )

        embeddings = np.asarray(
            vectors,
            dtype=np.float32,
        )

        if embeddings.ndim != 2:
            raise ValueError("vectors debe tener dos dimensiones.")

        if embeddings.shape[1] != self._dimensions:
            raise ValueError(
                f"Dimensión de vector incorrecta: {embeddings.shape[1]} != {self._dimensions}"
            )

        if ids.ndim != 1:
            raise ValueError("vector_ids debe ser un array 1D.")

        if len(ids) != len(embeddings):
            raise ValueError("vector_ids y vectors deben contener el mismo número de elementos.")

        if len(set(ids.tolist())) != len(ids):
            raise ValueError("vector_ids contiene IDs duplicados.")

        embeddings = np.ascontiguousarray(
            embeddings,
            dtype=np.float32,
        )

        ids = np.ascontiguousarray(
            ids,
            dtype=np.int64,
        )

        with self._lock:
            self._index.add_with_ids(
                embeddings,
                ids,
            )

    def remove(
        self,
        vector_ids: Int64Array,
    ) -> int:
        ids = np.asarray(
            vector_ids,
            dtype=np.int64,
        )

        if ids.ndim != 1:
            raise ValueError("vector_ids debe ser un array 1D.")

        if ids.size == 0:
            return 0

        ids = np.ascontiguousarray(
            ids,
            dtype=np.int64,
        )

        selector = faiss.IDSelectorBatch(ids)

        with self._lock:
            removed = self._index.remove_ids(selector)

        return int(removed)

    def search(
        self,
        query: FloatArray,
        *,
        limit: int,
    ) -> list[VectorSearchMatch]:
        if limit <= 0:
            raise ValueError("limit debe ser superior a cero.")

        vector = np.asarray(
            query,
            dtype=np.float32,
        )

        if vector.ndim == 1:
            vector = vector.reshape(
                1,
                -1,
            )

        expected_shape = (
            1,
            self._dimensions,
        )

        if vector.shape != expected_shape:
            raise ValueError(f"La consulta debe tener forma {expected_shape}.")

        vector = np.ascontiguousarray(
            vector,
            dtype=np.float32,
        )

        with self._lock:
            (
                distances,
                ids,
            ) = self._index.search(
                vector,
                limit,
            )

        matches: list[VectorSearchMatch] = []

        for (
            vector_id,
            similarity,
        ) in zip(
            ids[0],
            distances[0],
            strict=True,
        ):
            numeric_id = int(vector_id)

            if numeric_id < 0:
                continue

            matches.append(
                VectorSearchMatch(
                    vector_id=(numeric_id),
                    similarity=float(similarity),
                )
            )

        return matches

    def save(self) -> None:
        with self._lock:
            save_faiss_index_atomic(
                self._index,
                self._path,
            )

    def _load_or_create(
        self,
    ) -> faiss.Index:
        if not self._path.exists():
            flat = faiss.IndexFlatIP(self._dimensions)

            return faiss.IndexIDMap2(flat)

        try:
            index = faiss.read_index(str(self._path))

        except Exception as exc:
            raise RuntimeError(f"No se pudo cargar el índice FAISS {self._path}: {exc}") from exc

        if index.d != self._dimensions:
            raise RuntimeError(
                "El índice FAISS tiene "
                f"dimensión {index.d}, "
                "pero el modelo requiere "
                f"{self._dimensions}."
            )

        return index
