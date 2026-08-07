from pathlib import Path

import pytest
from PIL import Image

from local_image_search.config import EngineSettings
from local_image_search.contracts.schemas import (
    ImageStatus,
    IndexingState,
)
from local_image_search.database import Database
from local_image_search.database.repositories import (
    FolderRepository,
    ImageRepository,
)
from local_image_search.indexing import (
    ImageIngestionCoordinator,
)


@pytest.mark.asyncio
async def test_ingestion_detects_duplicate_images(
    tmp_path: Path,
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()

    first_path = images_dir / "first.png"
    duplicate_path = images_dir / "duplicate.png"

    image = Image.new(
        mode="RGB",
        size=(128, 128),
    )

    image.save(first_path, format="PNG")

    duplicate_path.write_bytes(first_path.read_bytes())

    settings = EngineSettings(
        data_dir=tmp_path / "data",
        worker_count=2,
    )

    database = Database(settings.resolved_database_path)

    await database.initialize()

    folder_repository = FolderRepository(database)
    image_repository = ImageRepository(database)

    coordinator = ImageIngestionCoordinator(
        settings=settings,
        folder_repository=folder_repository,
        image_repository=image_repository,
    )

    summary = await coordinator.ingest_folder(
        images_dir,
        recursive=True,
    )

    assert summary.state is IndexingState.COMPLETED

    assert summary.discovered_files == 2

    assert summary.indexed_images == 1
    assert summary.duplicate_images == 1

    first = await image_repository.get_by_path(first_path.resolve())

    duplicate = await image_repository.get_by_path(duplicate_path.resolve())

    assert first is not None
    assert duplicate is not None

    assert first.metadata.sha256 == duplicate.metadata.sha256

    statuses = {
        first.metadata.status,
        duplicate.metadata.status,
    }

    assert statuses == {
        ImageStatus.VALID,
        ImageStatus.DUPLICATE,
    }


@pytest.mark.asyncio
async def test_second_ingestion_skips_unchanged_images(
    tmp_path: Path,
) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()

    image_path = images_dir / "sample.png"

    Image.new(
        mode="RGB",
        size=(100, 80),
    ).save(
        image_path,
        format="PNG",
    )

    settings = EngineSettings(
        data_dir=tmp_path / "data",
        worker_count=1,
    )

    database = Database(settings.resolved_database_path)

    await database.initialize()

    coordinator = ImageIngestionCoordinator(
        settings=settings,
        folder_repository=FolderRepository(database),
        image_repository=ImageRepository(database),
    )

    first = await coordinator.ingest_folder(images_dir)

    second = await coordinator.ingest_folder(images_dir)

    assert first.indexed_images == 1

    assert second.indexed_images == 0
    assert second.skipped_images == 1
