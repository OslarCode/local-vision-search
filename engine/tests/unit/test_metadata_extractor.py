from pathlib import Path

import pytest
from PIL import Image

from local_image_search.contracts.schemas import (
    ImageFormat,
)
from local_image_search.indexing.metadata_extractor import (
    ImageMetadataExtractor,
    InvalidImageError,
)


def test_extract_png_metadata(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "sample.png"

    image = Image.new(
        mode="RGB",
        size=(320, 240),
    )

    image.save(image_path, format="PNG")

    extractor = ImageMetadataExtractor(max_size_bytes=10_000_000)

    metadata = extractor.extract(image_path)

    assert metadata.absolute_path == image_path.resolve()
    assert metadata.file_name == "sample.png"

    assert metadata.format is ImageFormat.PNG

    assert metadata.mime_type == "image/png"

    assert metadata.dimensions.width == 320
    assert metadata.dimensions.height == 240

    assert metadata.file_size_bytes > 0


def test_rejects_fake_image(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "fake.jpg"

    image_path.write_text(
        "Esto no es una imagen.",
        encoding="utf-8",
    )

    extractor = ImageMetadataExtractor(max_size_bytes=10_000_000)

    with pytest.raises(InvalidImageError):
        extractor.extract(image_path)
