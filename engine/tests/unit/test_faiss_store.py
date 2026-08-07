from pathlib import Path

import numpy as np

from local_image_search.vector_store import (
    FaissVectorStore,
)


def test_add_search_and_persist(
    tmp_path: Path,
) -> None:
    index_path = tmp_path / "vectors.faiss"

    store = FaissVectorStore(
        path=index_path,
        dimensions=3,
    )

    ids = np.asarray(
        [10, 20, 30],
        dtype=np.int64,
    )

    vectors = np.asarray(
        [
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )

    store.add(
        ids,
        vectors,
    )

    store.save()

    matches = store.search(
        np.asarray(
            [
                [
                    1.0,
                    0.0,
                    0.0,
                ]
            ],
            dtype=np.float32,
        ),
        limit=3,
    )

    assert matches[0].vector_id == 10

    assert abs(matches[0].similarity - 1.0) < 1e-6

    restored = FaissVectorStore(
        path=index_path,
        dimensions=3,
    )

    assert restored.count == 3

    restored_matches = restored.search(
        np.asarray(
            [
                [
                    0.0,
                    1.0,
                    0.0,
                ]
            ],
            dtype=np.float32,
        ),
        limit=1,
    )

    assert restored_matches[0].vector_id == 20
