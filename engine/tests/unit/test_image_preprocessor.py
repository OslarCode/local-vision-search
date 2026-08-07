from pathlib import Path

import numpy as np
from PIL import Image

from local_image_search.embeddings.image_preprocessor import (
    ClipImagePreprocessor,
)


def test_preprocessor_produces_clip_shape(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "image.png"

    image = Image.new(
        "RGB",
        (640, 480),
        (128, 64, 32),
    )

    image.save(
        image_path,
        format="PNG",
    )

    preprocessor = ClipImagePreprocessor()

    tensor = preprocessor.preprocess(image_path)

    assert tensor.shape == (
        3,
        224,
        224,
    )

    assert tensor.dtype == np.float32

    assert tensor.flags["C_CONTIGUOUS"]
