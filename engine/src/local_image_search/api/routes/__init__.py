from .folders import (
    router as folders_router,
)
from .health import (
    router as health_router,
)
from .images import (
    router as images_router,
)
from .indexing import (
    router as indexing_router,
)
from .search import (
    router as search_router,
)
from .system import (
    router as system_router,
)

__all__ = [
    "folders_router",
    "health_router",
    "images_router",
    "indexing_router",
    "search_router",
    "system_router",
]
