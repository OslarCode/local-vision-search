from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from local_image_search.api.jobs import (
    IndexingJobBusyError,
    IndexingJobManager,
    IndexingJobManagerClosedError,
)
from local_image_search.contracts.schemas import (
    JobState,
)


class FakeSummary:
    def model_copy(
        self,
        *,
        update: dict[str, Any],
    ) -> None:
        del update

        return None


class BlockingCoordinator:
    def __init__(
        self,
    ) -> None:
        self.started = asyncio.Event()

        self.release = asyncio.Event()

        self.cancel_detected = asyncio.Event()

    async def ingest_folder(
        self,
        folder_path: Path,
        *,
        recursive: bool,
        follow_symlinks: bool,
        force_reindex: bool,
        progress_callback: Any,
        cancel_event: (asyncio.Event | None),
    ) -> FakeSummary:
        del folder_path
        del recursive
        del follow_symlinks
        del force_reindex
        del progress_callback

        self.started.set()

        while not self.release.is_set():
            if cancel_event is not None and cancel_event.is_set():
                self.cancel_detected.set()

                return FakeSummary()

            await asyncio.sleep(0.01)

        return FakeSummary()


class FakeEmbeddingIndexer:
    def __init__(
        self,
    ) -> None:
        self.calls = 0

        self.started = asyncio.Event()

    async def index_pending(
        self,
        *,
        cancel_event: (asyncio.Event | None) = None,
    ) -> None:
        self.calls += 1

        self.started.set()

        if cancel_event is not None and cancel_event.is_set():
            return


@pytest.mark.asyncio
async def test_second_active_job_is_rejected(
    tmp_path: Path,
) -> None:
    coordinator = BlockingCoordinator()

    indexer = FakeEmbeddingIndexer()

    manager = IndexingJobManager(
        coordinator=coordinator,  # type: ignore[arg-type]
        embedding_indexer=indexer,  # type: ignore[arg-type]
    )

    first = await manager.start(
        folder_path=tmp_path,
        recursive=True,
        follow_symlinks=False,
        force_reindex=False,
    )

    await asyncio.wait_for(
        coordinator.started.wait(),
        timeout=1.0,
    )

    with pytest.raises(
        IndexingJobBusyError,
        match="en curso",
    ):
        await manager.start(
            folder_path=tmp_path,
            recursive=True,
            follow_symlinks=False,
            force_reindex=False,
        )

    requested = await manager.cancel(first.job_id)

    assert requested

    await manager.shutdown()


@pytest.mark.asyncio
async def test_shutdown_cancels_active_job(
    tmp_path: Path,
) -> None:
    coordinator = BlockingCoordinator()

    indexer = FakeEmbeddingIndexer()

    manager = IndexingJobManager(
        coordinator=coordinator,  # type: ignore[arg-type]
        embedding_indexer=indexer,  # type: ignore[arg-type]
    )

    job = await manager.start(
        folder_path=tmp_path,
        recursive=True,
        follow_symlinks=False,
        force_reindex=False,
    )

    await asyncio.wait_for(
        coordinator.started.wait(),
        timeout=1.0,
    )

    await asyncio.wait_for(
        manager.shutdown(),
        timeout=2.0,
    )

    await asyncio.wait_for(
        coordinator.cancel_detected.wait(),
        timeout=1.0,
    )

    current = await manager.get(job.job_id)

    assert current is not None

    assert current.state is JobState.CANCELLED

    assert current.summary is None

    assert indexer.calls == 0


@pytest.mark.asyncio
async def test_manager_rejects_jobs_after_shutdown(
    tmp_path: Path,
) -> None:
    coordinator = BlockingCoordinator()

    indexer = FakeEmbeddingIndexer()

    manager = IndexingJobManager(
        coordinator=coordinator,  # type: ignore[arg-type]
        embedding_indexer=indexer,  # type: ignore[arg-type]
    )

    await manager.shutdown()

    with pytest.raises(
        IndexingJobManagerClosedError,
        match="cerrando",
    ):
        await manager.start(
            folder_path=tmp_path,
            recursive=True,
            follow_symlinks=False,
            force_reindex=False,
        )
