from __future__ import annotations

from typing import cast

from fastapi import (
    HTTPException,
    Request,
)
from starlette import status

from local_image_search.api.state import (
    ApplicationState,
)


def get_application_state(
    request: Request,
) -> ApplicationState:
    raw_state = getattr(
        request.app.state,
        "engine",
        None,
    )

    if raw_state is None:
        raise HTTPException(
            status_code=(status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=("El engine todavía no está inicializado."),
        )

    return cast(
        ApplicationState,
        raw_state,
    )
