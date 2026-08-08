from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)
from starlette import status

from local_image_search.api.auth import (
    require_api_token,
)
from local_image_search.api.dependencies import (
    get_application_state,
)
from local_image_search.api.schemas import (
    QueryImagePreviewRequest,
    QueryImagePreviewResponse,
)
from local_image_search.api.state import (
    ApplicationState,
)
from local_image_search.contracts.schemas import (
    ImageDimensions,
)
from local_image_search.database.repositories.previews import (
    PreviewRepository,
)
from local_image_search.storage.preview import (
    create_image_preview,
)

router = APIRouter(
    prefix="/v1/images",
    tags=["images"],
    dependencies=[Depends(require_api_token)],
)


def _validate_query_image(
    *,
    path: Path,
    state: ApplicationState,
) -> Path:
    if not path.is_absolute():
        raise ValueError("imagePath debe ser una ruta absoluta.")

    try:
        resolved = path.resolve(strict=True)

    except FileNotFoundError as exc:
        raise FileNotFoundError(f"La imagen no existe: {path}") from exc

    if not resolved.is_file():
        raise ValueError("imagePath debe apuntar a un archivo.")

    extension = resolved.suffix.lower().lstrip(".")

    if extension not in state.settings.extension_set:
        raise ValueError("El formato de la imagen no está permitido.")

    try:
        size = resolved.stat().st_size

    except OSError as exc:
        raise OSError(f"No se pudo consultar el archivo {resolved}.") from exc

    if size > state.settings.max_image_size_bytes:
        raise ValueError("La imagen supera el tamaño máximo permitido.")

    return resolved


@router.get(
    "/{image_id}/preview",
    response_class=Response,
)
async def image_preview(
    image_id: UUID,
    state: ApplicationState = Depends(get_application_state),
) -> Response:
    repository = PreviewRepository(state.database)

    path = await repository.get_image_path(image_id)

    if path is None:
        raise HTTPException(
            status_code=(status.HTTP_404_NOT_FOUND),
            detail=("La imagen no está registrada."),
        )

    preview = await asyncio.to_thread(
        create_image_preview,
        path,
    )

    return Response(
        content=preview.content,
        media_type="image/webp",
        headers={
            "Cache-Control": "private, max-age=300",
        },
    )


@router.post(
    "/query-preview",
    response_model=(QueryImagePreviewResponse),
)
async def query_image_preview(
    request: QueryImagePreviewRequest,
    state: ApplicationState = Depends(get_application_state),
) -> QueryImagePreviewResponse:
    path = _validate_query_image(
        path=request.image_path,
        state=state,
    )

    preview = await asyncio.to_thread(
        create_image_preview,
        path,
    )

    encoded = base64.b64encode(preview.content).decode("ascii")

    return QueryImagePreviewResponse(
        data_url=(f"data:image/webp;base64,{encoded}"),
        dimensions=ImageDimensions(
            width=preview.width,
            height=preview.height,
        ),
    )
