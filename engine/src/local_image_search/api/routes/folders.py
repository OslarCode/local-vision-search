from __future__ import annotations

import asyncio
from uuid import UUID

import numpy as np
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
from local_image_search.api.schemas import (
    DeleteFolderResponse,
    FolderListResponse,
)
from local_image_search.api.state import (
    ApplicationState,
)
from local_image_search.contracts.schemas import (
    IndexedFolder,
)

router = APIRouter(
    prefix="/v1/folders",
    tags=["folders"],
    dependencies=[Depends(require_api_token)],
)


@router.get(
    "",
    response_model=FolderListResponse,
)
async def list_folders(
    state: ApplicationState = Depends(get_application_state),
) -> FolderListResponse:
    folders = await state.folder_repository.list_all()

    return FolderListResponse(folders=folders)


@router.get(
    "/{folder_id}",
    response_model=IndexedFolder,
)
async def get_folder(
    folder_id: UUID,
    state: ApplicationState = Depends(get_application_state),
) -> IndexedFolder:
    folder = await state.folder_repository.get(folder_id)

    if folder is None:
        raise HTTPException(
            status_code=(status.HTTP_404_NOT_FOUND),
            detail=("La carpeta indexada no existe."),
        )

    return folder


@router.delete(
    "/{folder_id}",
    response_model=DeleteFolderResponse,
)
async def delete_folder(
    folder_id: UUID,
    state: ApplicationState = Depends(get_application_state),
) -> DeleteFolderResponse:
    folder = await state.folder_repository.get(folder_id)

    if folder is None:
        raise HTTPException(
            status_code=(status.HTTP_404_NOT_FOUND),
            detail=("La carpeta indexada no existe."),
        )

    vector_ids = await state.embedding_repository.vector_ids_for_folder(folder_id)

    removed_vectors = 0

    if vector_ids:
        vector_array = np.asarray(
            vector_ids,
            dtype=np.int64,
        )

        removed_vectors = await asyncio.to_thread(
            state.vector_store.remove,
            vector_array,
        )

        await asyncio.to_thread(state.vector_store.save)

    deleted = await state.folder_repository.delete(folder_id)

    return DeleteFolderResponse(
        folder_id=folder_id,
        removed_vectors=removed_vectors,
        deleted=deleted,
    )
