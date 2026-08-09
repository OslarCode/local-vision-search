from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from starlette import status

from local_image_search.api.auth import (
    require_api_token,
)
from local_image_search.api.dependencies import (
    get_application_state,
)
from local_image_search.api.jobs import (
    IndexingJobBusyError,
    IndexingJobManagerClosedError,
)
from local_image_search.api.schemas import (
    CancelIndexingResponse,
    IndexingJobResponse,
)
from local_image_search.api.state import (
    ApplicationState,
)
from local_image_search.contracts.schemas import (
    IndexFolderRequest,
    IndexingState,
)

router = APIRouter(
    prefix="/v1/indexing",
    tags=["indexing"],
    dependencies=[Depends(require_api_token)],
)


@router.post(
    "",
    response_model=(IndexingJobResponse),
    status_code=(status.HTTP_202_ACCEPTED),
)
async def start_indexing(
    request: IndexFolderRequest,
    state: ApplicationState = Depends(get_application_state),
) -> IndexingJobResponse:
    folder_path = Path(request.folder_path)

    if not folder_path.is_absolute():
        raise ValueError("folderPath debe ser una ruta absoluta.")

    if not folder_path.is_dir():
        raise FileNotFoundError(f"La carpeta no existe: {folder_path}")

    try:
        return await state.job_manager.start(
            folder_path=(folder_path),
            recursive=(request.recursive),
            follow_symlinks=(request.follow_symlinks),
            force_reindex=(request.force_reindex),
        )

    except IndexingJobBusyError as exc:
        raise HTTPException(
            status_code=(status.HTTP_409_CONFLICT),
            detail=str(exc),
        ) from exc

    except IndexingJobManagerClosedError as exc:
        raise HTTPException(
            status_code=(status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=str(exc),
        ) from exc


@router.get(
    "/{job_id}",
    response_model=(IndexingJobResponse),
)
async def get_indexing_job(
    job_id: UUID,
    state: ApplicationState = Depends(get_application_state),
) -> IndexingJobResponse:
    job = await state.job_manager.get(job_id)

    if job is None:
        raise HTTPException(
            status_code=(status.HTTP_404_NOT_FOUND),
            detail=("El trabajo de indexación no existe."),
        )

    return job


@router.post(
    "/{job_id}/cancel",
    response_model=(CancelIndexingResponse),
)
async def cancel_indexing_job(
    job_id: UUID,
    state: ApplicationState = Depends(get_application_state),
) -> CancelIndexingResponse:
    job = await state.job_manager.get(job_id)

    if job is None:
        raise HTTPException(
            status_code=(status.HTTP_404_NOT_FOUND),
            detail=("El trabajo de indexación no existe."),
        )

    requested = await state.job_manager.cancel(job_id)

    return CancelIndexingResponse(
        job_id=job_id,
        state=(IndexingState.CANCELLED if requested else IndexingState.COMPLETED),
        cancellation_requested=(requested),
    )
