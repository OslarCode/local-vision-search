from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import (
    RequestValidationError,
)
from fastapi.responses import JSONResponse
from starlette import status

from local_image_search.contracts.schemas import (
    ApiError,
    ApiErrorResponse,
    ErrorCode,
)


def _response(
    *,
    status_code: int,
    code: ErrorCode,
    message: str,
) -> JSONResponse:
    payload = ApiErrorResponse(
        error=ApiError(
            code=code,
            message=message,
            details=None,
            request_id=uuid4(),
        )
    )

    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(
            mode="json",
            by_alias=True,
        ),
    )


def register_exception_handlers(
    app: FastAPI,
) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        del request

        return _response(
            status_code=(status.HTTP_422_UNPROCESSABLE_ENTITY),
            code=(ErrorCode.VALIDATION_ERROR),
            message=str(exc),
        )

    @app.exception_handler(FileNotFoundError)
    async def file_not_found_handler(
        request: Request,
        exc: FileNotFoundError,
    ) -> JSONResponse:
        del request

        return _response(
            status_code=(status.HTTP_404_NOT_FOUND),
            code=(ErrorCode.FILE_NOT_FOUND),
            message=str(exc),
        )

    @app.exception_handler(PermissionError)
    async def permission_handler(
        request: Request,
        exc: PermissionError,
    ) -> JSONResponse:
        del request

        return _response(
            status_code=(status.HTTP_403_FORBIDDEN),
            code=(ErrorCode.PERMISSION_DENIED),
            message=str(exc),
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(
        request: Request,
        exc: ValueError,
    ) -> JSONResponse:
        del request

        return _response(
            status_code=(status.HTTP_400_BAD_REQUEST),
            code=(ErrorCode.VALIDATION_ERROR),
            message=str(exc),
        )

    @app.exception_handler(Exception)
    async def generic_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        del request

        return _response(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            code=(ErrorCode.INTERNAL_ERROR),
            message=(f"Se produjo un error interno del engine: {exc}"),
        )
