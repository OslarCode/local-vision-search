from __future__ import annotations

import uvicorn

from local_image_search.config import (
    get_settings,
)


def main() -> None:
    settings = get_settings()

    uvicorn.run(
        "local_image_search.api.app:app",
        host=settings.host,
        port=settings.port,
        log_level=(settings.log_level.lower()),
        access_log=False,
        server_header=False,
        date_header=False,
        proxy_headers=False,
        reload=False,
        workers=1,
    )


if __name__ == "__main__":
    main()
