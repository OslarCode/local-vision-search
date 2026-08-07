from pathlib import Path

import pytest

from local_image_search.indexing.duplicate_detector import (
    calculate_sha256,
)


def test_calculate_sha256_returns_stable_hash(
    tmp_path: Path,
) -> None:
    test_file = tmp_path / "example.bin"

    test_file.write_bytes(b"local-vision-search")

    first = calculate_sha256(
        test_file,
        max_size_bytes=1024,
    )

    second = calculate_sha256(
        test_file,
        max_size_bytes=1024,
    )

    assert len(first) == 64
    assert first == second


def test_calculate_sha256_changes_when_content_changes(
    tmp_path: Path,
) -> None:
    test_file = tmp_path / "example.bin"

    test_file.write_bytes(b"first")

    first = calculate_sha256(
        test_file,
        max_size_bytes=1024,
    )

    test_file.write_bytes(b"second")

    second = calculate_sha256(
        test_file,
        max_size_bytes=1024,
    )

    assert first != second


def test_calculate_sha256_rejects_oversized_file(
    tmp_path: Path,
) -> None:
    test_file = tmp_path / "large.bin"

    test_file.write_bytes(b"0123456789")

    with pytest.raises(ValueError):
        calculate_sha256(
            test_file,
            max_size_bytes=5,
        )
