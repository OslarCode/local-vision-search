import numpy as np
import pytest

from local_image_search.embeddings import (
    normalize_embeddings,
)


def test_normalize_embeddings() -> None:
    vectors = np.asarray(
        [
            [3.0, 4.0],
            [5.0, 12.0],
        ],
        dtype=np.float32,
    )

    normalized = normalize_embeddings(vectors)

    norms = np.linalg.norm(
        normalized,
        axis=1,
    )

    np.testing.assert_allclose(
        norms,
        np.ones(2),
        atol=1e-6,
    )


def test_reject_zero_embedding() -> None:
    vectors = np.zeros(
        (1, 512),
        dtype=np.float32,
    )

    with pytest.raises(ValueError):
        normalize_embeddings(vectors)
