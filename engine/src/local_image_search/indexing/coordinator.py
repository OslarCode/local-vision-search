from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from local_image_search.config import EngineSettings
from local_image_search.contracts.schemas import (
    ErrorCode,
    ImageMetadata,
    ImageStatus,
    IndexingFailure,
    IndexingProgress,
    IndexingState,
    IndexingSummary,
)
from local_image_search.database.repositories import (
    FolderRepository,
    ImageRepository,
)
from local_image_search.indexing.duplicate_detector import (
    calculate_sha256,
)
from local_image_search.indexing.image_scanner import (
    DiscoveredImage,
    ImageScanner,
)
from local_image_search.indexing.metadata_extractor import (
    ImageMetadataExtractor,
    ImageTooLargeError,
    InvalidImageError,
    UnsupportedImageError,
)
from local_image_search.storage import (
    normalize_existing_directory,
)

ProgressCallback = Callable[
    [IndexingProgress],
    Awaitable[None],
]

MAX_FAILURE_DETAILS = 1000


class ImageIngestionCoordinator:
    def __init__(
        self,
        *,
        settings: EngineSettings,
        folder_repository: FolderRepository,
        image_repository: ImageRepository,
    ) -> None:
        self._settings = settings
        self._folder_repository = folder_repository
        self._image_repository = image_repository

        self._metadata_extractor = ImageMetadataExtractor(
            max_size_bytes=settings.max_image_size_bytes
        )

        self._deduplication_lock = asyncio.Lock()

    async def ingest_folder(
        self,
        folder_path: Path,
        *,
        recursive: bool = True,
        follow_symlinks: bool | None = None,
        force_reindex: bool = False,
        progress_callback: ProgressCallback | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> IndexingSummary:
        root = normalize_existing_directory(folder_path)

        effective_follow_symlinks = (
            self._settings.follow_symlinks if follow_symlinks is None else follow_symlinks
        )

        folder = await self._folder_repository.upsert(
            absolute_path=root,
            recursive=recursive,
            follow_symlinks=effective_follow_symlinks,
        )

        job_id = uuid4()
        started_at = datetime.now(UTC)

        counters = _Counters()

        failures: list[IndexingFailure] = []

        queue: asyncio.Queue[Path | None] = asyncio.Queue(
            maxsize=max(
                16,
                self._settings.resolved_worker_count * 4,
            )
        )

        counter_lock = asyncio.Lock()

        scanner = ImageScanner(
            allowed_extensions=self._settings.extension_set,
            recursive=recursive,
            follow_symlinks=effective_follow_symlinks,
        )

        async def register_failure(
            failure: IndexingFailure,
        ) -> None:
            async with counter_lock:
                counters.failed_images += 1

                if len(failures) < MAX_FAILURE_DETAILS:
                    failures.append(failure)

        async def producer() -> None:
            try:
                for item in scanner.scan(root):
                    if self._is_cancelled(cancel_event):
                        break

                    if isinstance(item, IndexingFailure):
                        await register_failure(item)
                        continue

                    async with counter_lock:
                        counters.discovered_files += 1

                    await queue.put(item.path)

                    await self._emit_progress(
                        callback=progress_callback,
                        job_id=job_id,
                        folder_id=folder.id,
                        state=IndexingState.SCANNING,
                        counters=counters,
                        current_path=item.path,
                        started_at=started_at,
                    )

            finally:
                for _ in range(self._settings.resolved_worker_count):
                    await queue.put(None)

        async def worker() -> None:
            while True:
                path = await queue.get()

                try:
                    if path is None:
                        return

                    if self._is_cancelled(cancel_event):
                        return

                    await self._process_image(
                        path=path,
                        folder_id=folder.id,
                        force_reindex=force_reindex,
                        counters=counters,
                        failures=failures,
                        counter_lock=counter_lock,
                    )

                    await self._emit_progress(
                        callback=progress_callback,
                        job_id=job_id,
                        folder_id=folder.id,
                        state=IndexingState.EXTRACTING_METADATA,
                        counters=counters,
                        current_path=path,
                        started_at=started_at,
                    )

                finally:
                    queue.task_done()

        workers = [
            asyncio.create_task(worker()) for _ in range(self._settings.resolved_worker_count)
        ]

        producer_task = asyncio.create_task(producer())

        try:
            await producer_task
            await queue.join()

            await asyncio.gather(*workers)

        except asyncio.CancelledError:
            if cancel_event is not None:
                cancel_event.set()

            for worker_task in workers:
                worker_task.cancel()

            await asyncio.gather(
                *workers,
                return_exceptions=True,
            )

            raise

        except Exception:
            for worker_task in workers:
                worker_task.cancel()

            await asyncio.gather(
                *workers,
                return_exceptions=True,
            )

            raise

        cancelled = self._is_cancelled(cancel_event)

        if not cancelled:
            await self._folder_repository.complete_indexing(folder.id)

        finished_at = datetime.now(UTC)

        final_state = IndexingState.CANCELLED if cancelled else IndexingState.COMPLETED

        summary = IndexingSummary(
            job_id=job_id,
            folder_id=folder.id,
            state=final_state,
            discovered_files=counters.discovered_files,
            indexed_images=counters.indexed_images,
            updated_images=counters.updated_images,
            duplicate_images=counters.duplicate_images,
            skipped_images=counters.skipped_images,
            failed_images=counters.failed_images,
            failures=failures,
            started_at=started_at,
            finished_at=finished_at,
            elapsed_seconds=max(
                0.0,
                (finished_at - started_at).total_seconds(),
            ),
        )

        await self._emit_progress(
            callback=progress_callback,
            job_id=job_id,
            folder_id=folder.id,
            state=final_state,
            counters=counters,
            current_path=None,
            started_at=started_at,
        )

        return summary

    async def _process_image(
        self,
        *,
        path: Path,
        folder_id: UUID,
        force_reindex: bool,
        counters: "_Counters",
        failures: list[IndexingFailure],
        counter_lock: asyncio.Lock,
    ) -> None:
        try:
            stat_result = await asyncio.to_thread(path.stat)

            existing = await self._image_repository.get_by_path(path)

            if (
                not force_reindex
                and existing is not None
                and existing.modified_ns == stat_result.st_mtime_ns
                and existing.metadata.file_size_bytes == stat_result.st_size
                and existing.metadata.status
                in {
                    ImageStatus.VALID,
                    ImageStatus.INDEXED,
                    ImageStatus.DUPLICATE,
                }
            ):
                async with counter_lock:
                    counters.processed_files += 1
                    counters.skipped_images += 1

                return

            sha256 = await asyncio.to_thread(
                calculate_sha256,
                path,
                max_size_bytes=(self._settings.max_image_size_bytes),
            )

            extracted = await asyncio.to_thread(
                self._metadata_extractor.extract,
                path,
            )

            now = datetime.now(UTC)

            async with self._deduplication_lock:
                canonical = await self._image_repository.find_canonical_by_sha256(
                    sha256,
                    excluding_path=path,
                )

                is_duplicate = canonical is not None

                image_status = ImageStatus.DUPLICATE if is_duplicate else ImageStatus.VALID

                image_id = existing.metadata.id if existing is not None else uuid4()

                metadata = ImageMetadata(
                    id=image_id,
                    folder_id=folder_id,
                    absolute_path=extracted.absolute_path,
                    file_name=extracted.file_name,
                    extension=extracted.extension,
                    format=extracted.format,
                    mime_type=extracted.mime_type,
                    dimensions=extracted.dimensions,
                    file_size_bytes=(extracted.file_size_bytes),
                    modified_at=extracted.modified_at,
                    created_at=extracted.created_at,
                    sha256=sha256,
                    status=image_status,
                    indexed_at=None,
                    embedding_version=None,
                )

                await self._image_repository.upsert(
                    metadata,
                    modified_ns=extracted.modified_ns,
                    discovered_at=now,
                    updated_at=now,
                )

            async with counter_lock:
                counters.processed_files += 1

                if is_duplicate:
                    counters.duplicate_images += 1
                elif existing is None:
                    counters.indexed_images += 1
                else:
                    counters.updated_images += 1

        except FileNotFoundError as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.FILE_NOT_FOUND,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

        except PermissionError as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.PERMISSION_DENIED,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

        except ImageTooLargeError as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.FILE_TOO_LARGE,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

        except UnsupportedImageError as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.UNSUPPORTED_IMAGE,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

        except InvalidImageError as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.CORRUPT_IMAGE,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

        except (OSError, ValueError) as exc:
            await self._record_processing_failure(
                path=path,
                code=ErrorCode.INDEXING_FAILED,
                message=str(exc),
                counters=counters,
                failures=failures,
                counter_lock=counter_lock,
            )

    @staticmethod
    async def _record_processing_failure(
        *,
        path: Path,
        code: ErrorCode,
        message: str,
        counters: "_Counters",
        failures: list[IndexingFailure],
        counter_lock: asyncio.Lock,
    ) -> None:
        async with counter_lock:
            counters.processed_files += 1
            counters.failed_images += 1

            if len(failures) < MAX_FAILURE_DETAILS:
                failures.append(
                    IndexingFailure(
                        path=path,
                        code=code,
                        message=message,
                    )
                )

    @staticmethod
    async def _emit_progress(
        *,
        callback: ProgressCallback | None,
        job_id: UUID,
        folder_id: UUID,
        state: IndexingState,
        counters: "_Counters",
        current_path: Path | None,
        started_at: datetime,
    ) -> None:
        if callback is None:
            return

        now = datetime.now(UTC)

        discovered = counters.discovered_files

        progress = (
            min(
                1.0,
                counters.processed_files / discovered,
            )
            if discovered > 0
            else 0.0
        )

        await callback(
            IndexingProgress(
                job_id=job_id,
                folder_id=folder_id,
                state=state,
                progress=progress,
                discovered_files=discovered,
                processed_files=(counters.processed_files),
                indexed_images=counters.indexed_images,
                duplicate_images=(counters.duplicate_images),
                skipped_images=counters.skipped_images,
                failed_images=counters.failed_images,
                current_path=current_path,
                started_at=started_at,
                elapsed_seconds=max(
                    0.0,
                    (now - started_at).total_seconds(),
                ),
            )
        )

    @staticmethod
    def _is_cancelled(
        cancel_event: asyncio.Event | None,
    ) -> bool:
        return cancel_event is not None and cancel_event.is_set()


class _Counters:
    def __init__(self) -> None:
        self.discovered_files = 0
        self.processed_files = 0

        self.indexed_images = 0
        self.updated_images = 0

        self.duplicate_images = 0
        self.skipped_images = 0

        self.failed_images = 0
