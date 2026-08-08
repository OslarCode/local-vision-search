from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, Request
from starlette import status

TOKEN_HEADER = "X-Local-Search-Token"


async def require_api_token(
    request: Request,
    x_local_search_token: str | None = Header(
        default=None,
        alias=TOKEN_HEADER,
    ),
) -> None:
    state = getattr(
        request.app.state,
        "engine",
        None,
    )

    if state is None:
        raise HTTPException(
            status_code=(status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=("El engine todavía no está disponible."),
        )

    if x_local_search_token is None:
        raise HTTPException(
            status_code=(status.HTTP_401_UNAUTHORIZED),
            detail=("Token local requerido."),
        )

    if not secrets.compare_digest(
        x_local_search_token,
        state.api_token,
    ):
        raise HTTPException(
            status_code=(status.HTTP_401_UNAUTHORIZED),
            detail=("Token local inválido."),
        )
