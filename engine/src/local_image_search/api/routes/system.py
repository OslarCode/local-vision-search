from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from starlette import status

from local_image_search.api.auth import (
    require_api_token,
)

router = APIRouter(
    prefix="/v1/system",
    tags=["system"],
    dependencies=[Depends(require_api_token)],
)


@router.post(
    "/shutdown",
    status_code=status.HTTP_202_ACCEPTED,
)
async def shutdown_engine(
    request: Request,
) -> dict[str, str]:
    callback = getattr(
        request.app.state,
        "shutdown_callback",
        None,
    )

    if callback is None:
        raise HTTPException(
            status_code=(status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=("El mecanismo de apagado del engine no está disponible."),
        )

    if not callable(callback):
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail=("El mecanismo de apagado del engine no es válido."),
        )

    typed_callback: Callable[[], None] = callback

    loop = asyncio.get_running_loop()

    loop.call_later(
        0.2,
        typed_callback,
    )

    return {
        "status": "shutting_down",
    }
