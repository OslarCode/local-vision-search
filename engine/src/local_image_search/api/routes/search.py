from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
)

from local_image_search.api.auth import (
    require_api_token,
)
from local_image_search.api.dependencies import (
    get_application_state,
)
from local_image_search.api.state import (
    ApplicationState,
)
from local_image_search.contracts.schemas import (
    SearchQuery,
    SearchResponse,
)

router = APIRouter(
    prefix="/v1/search",
    tags=["search"],
    dependencies=[Depends(require_api_token)],
)


@router.post(
    "",
    response_model=SearchResponse,
)
async def search(
    query: SearchQuery,
    state: ApplicationState = Depends(get_application_state),
) -> SearchResponse:
    return await state.search_service.search(query)
