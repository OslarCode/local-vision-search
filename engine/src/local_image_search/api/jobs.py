from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from local_image_search.api.schemas import (
    IndexingJobResponse,
)
from local_image_search.contracts.schemas import (
    IndexingProgress,
    IndexingSummary,
    JobState,
)
from local_image_search.indexing import (
    EmbeddingIndexer,
    ImageIngestionCoordinator,
    MissingFileReconciler,
)

TERMINAL_STATES = {
    JobState.COMPLETED,
    JobState.CANCELLED,
    JobState.FAILED,
}


class IndexingJobBusyError(RuntimeError):
    pass


class IndexingJobManagerClosedError(RuntimeError):
    pass


@dataclass(slots=True)
class _JobRecord:
    job_id: UUID
    state: JobState
    created_at: datetime

    progress: IndexingProgress | None = None
    summary: IndexingSummary | None = None

    error: str | None = None

    cancel_event: asyncio.Event | None = None
    task: asyncio.Task[None] | None = None


class IndexingJobManager:
    def __init__(
        self,
        *,
        coordinator: ImageIngestionCoordinator,
        embedding_indexer: EmbeddingIndexer,
        missing_file_reconciler: (MissingFileReconciler | None) = None,
    ) -> None:
        self._coordinator = coordinator

        self._embedding_indexer = embedding_indexer

        self._missing_file_reconciler = missing_file_reconciler

        self._jobs: dict[
            UUID,
            _JobRecord,
        ] = {}

        self._lock = asyncio.Lock()

        self._execution_lock = asyncio.Lock()

        self._accepting_jobs = True

    async def start(
        self,
        *,
        folder_path: Path,
        recursive: bool,
        follow_symlinks: bool,
        force_reindex: bool,
    ) -> IndexingJobResponse:
        async with self._lock:
            if not self._accepting_jobs:
                raise (IndexingJobManagerClosedError("El gestor de indexación se está cerrando."))

            if self._has_active_job():
                raise IndexingJobBusyError("Ya existe una indexación en curso.")

            job_id = uuid4()

            record = _JobRecord(
                job_id=job_id,
                state=JobState.QUEUED,
                created_at=(datetime.now(UTC)),
                cancel_event=(asyncio.Event()),
            )

            self._jobs[job_id] = record

            record.task = asyncio.create_task(
                self._run(
                    record=record,
                    folder_path=(folder_path),
                    recursive=recursive,
                    follow_symlinks=(follow_symlinks),
                    force_reindex=(force_reindex),
                ),
                name=(f"indexing-{job_id}"),
            )

            return self._to_response(record)

    async def get(
        self,
        job_id: UUID,
    ) -> IndexingJobResponse | None:
        async with self._lock:
            record = self._jobs.get(job_id)

            if record is None:
                return None

            return self._to_response(record)

    async def cancel(
        self,
        job_id: UUID,
    ) -> bool:
        async with self._lock:
            record = self._jobs.get(job_id)

            if record is None:
                return False

            if record.cancel_event is None:
                return False

            if record.state in TERMINAL_STATES:
                return False

            record.cancel_event.set()

            return True

    async def shutdown(
        self,
    ) -> None:
        async with self._lock:
            self._accepting_jobs = False

            records = list(self._jobs.values())

        tasks: list[asyncio.Task[None]] = []

        for record in records:
            if record.cancel_event is not None:
                record.cancel_event.set()

            if record.task is not None and not record.task.done():
                tasks.append(record.task)

        if tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

    async def _run(
        self,
        *,
        record: _JobRecord,
        folder_path: Path,
        recursive: bool,
        follow_symlinks: bool,
        force_reindex: bool,
    ) -> None:
        async with self._execution_lock:
            if self._is_cancelled(record):
                record.state = JobState.CANCELLED

                return

            record.state = JobState.RUNNING

            async def progress_callback(
                progress: IndexingProgress,
            ) -> None:
                record.progress = progress.model_copy(update={"job_id": record.job_id})

            try:
                summary = await self._coordinator.ingest_folder(
                    folder_path,
                    recursive=recursive,
                    follow_symlinks=(follow_symlinks),
                    force_reindex=(force_reindex),
                    progress_callback=(progress_callback),
                    cancel_event=(record.cancel_event),
                )

                record.summary = summary.model_copy(update={"job_id": record.job_id})

                if self._is_cancelled(record):
                    record.state = JobState.CANCELLED

                    return

                if self._missing_file_reconciler is not None:
                    await self._missing_file_reconciler.reconcile(summary.folder_id)

                if self._is_cancelled(record):
                    record.state = JobState.CANCELLED

                    return

                await self._embedding_indexer.index_pending(cancel_event=(record.cancel_event))

                if self._is_cancelled(record):
                    record.state = JobState.CANCELLED

                    return

                record.state = JobState.COMPLETED

            except asyncio.CancelledError:
                record.state = JobState.CANCELLED

                raise

            except Exception as exc:
                record.state = JobState.FAILED

                record.error = str(exc)

    def _has_active_job(
        self,
    ) -> bool:
        return any(record.state not in TERMINAL_STATES for record in self._jobs.values())

    @staticmethod
    def _is_cancelled(
        record: _JobRecord,
    ) -> bool:
        return record.cancel_event is not None and record.cancel_event.is_set()

    @staticmethod
    def _to_response(
        record: _JobRecord,
    ) -> IndexingJobResponse:
        return IndexingJobResponse(
            job_id=record.job_id,
            state=record.state,
            created_at=(record.created_at),
            progress=record.progress,
            summary=record.summary,
            error=record.error,
        )
