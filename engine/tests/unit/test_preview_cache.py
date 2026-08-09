from __future__ import annotations

import time
from pathlib import Path

from PIL import Image

from local_image_search.storage.preview import (
    clear_preview_cache,
    get_image_preview,
    preview_cache_item_count,
    preview_cache_size_bytes,
)


def create_test_image(
    path: Path,
    *,
    width: int = 800,
    height: int = 600,
) -> None:
    image = Image.new(
        "RGB",
        (
            width,
            height,
        ),
        (
            120,
            80,
            40,
        ),
    )

    image.save(
        path,
        format="JPEG",
        quality=90,
    )


def test_preview_is_cached(
    tmp_path: Path,
) -> None:
    clear_preview_cache()

    image_path = tmp_path / "image.jpg"

    create_test_image(image_path)

    first = get_image_preview(image_path)

    second = get_image_preview(image_path)

    assert first is second

    assert preview_cache_item_count() == 1

    assert preview_cache_size_bytes() == len(first.content)


def test_cache_is_invalidated_when_file_changes(
    tmp_path: Path,
) -> None:
    clear_preview_cache()

    image_path = tmp_path / "image.jpg"

    create_test_image(
        image_path,
        width=800,
        height=600,
    )

    first = get_image_preview(image_path)

    time.sleep(0.01)

    create_test_image(
        image_path,
        width=320,
        height=240,
    )

    second = get_image_preview(image_path)

    assert first is not second

    assert first.width == 800
    assert first.height == 600

    assert second.width == 320
    assert second.height == 240


def test_clear_preview_cache(
    tmp_path: Path,
) -> None:
    clear_preview_cache()

    image_path = tmp_path / "image.jpg"

    create_test_image(image_path)

    get_image_preview(image_path)

    assert preview_cache_item_count() == 1

    clear_preview_cache()

    assert preview_cache_item_count() == 0

    assert preview_cache_size_bytes() == 0
