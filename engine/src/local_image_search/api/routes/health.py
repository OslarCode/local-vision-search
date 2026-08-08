from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
)

from local_image_search import (
    __version__,
)
from local_image_search.api.auth import (
    require_api_token,
)
from local_image_search.api.dependencies import (
    get_application_state,
)
from local_image_search.api.schemas import (
    EngineHealthResponse,
)
from local_image_search.api.state import (
    ApplicationState,
)

router = APIRouter(
    prefix="/v1",
    tags=["health"],
)


@router.get(
    "/health",
    response_model=EngineHealthResponse,
    dependencies=[Depends(require_api_token)],
)
async def health(
    state: ApplicationState = Depends(get_application_state),
) -> EngineHealthResponse:
    return EngineHealthResponse(
        status="ok",
        version=__version__,
        model_loaded=True,
        vector_count=(state.vector_store.count),
        database_ready=(state.database.path.is_file()),
    )
