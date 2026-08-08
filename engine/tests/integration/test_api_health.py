from fastapi import FastAPI
from fastapi.testclient import TestClient

from local_image_search.api.app import (
    create_app,
)


def test_create_app() -> None:
    app = create_app()

    assert isinstance(
        app,
        FastAPI,
    )


def test_health_route_exists() -> None:
    app = create_app()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/v1/health")

    assert response.status_code == 401


def test_folders_route_exists() -> None:
    app = create_app()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/v1/folders")

    assert response.status_code == 401


def test_indexing_route_exists() -> None:
    app = create_app()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.post(
            "/v1/indexing",
            json={},
        )

    assert response.status_code == 401


def test_search_route_exists() -> None:
    app = create_app()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        response = client.post(
            "/v1/search",
            json={},
        )

    assert response.status_code == 401


def test_documentation_routes_are_disabled() -> None:
    app = create_app()

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        docs_response = client.get("/docs")

        redoc_response = client.get("/redoc")

        openapi_response = client.get("/openapi.json")

    assert docs_response.status_code == 404

    assert redoc_response.status_code == 404

    assert openapi_response.status_code == 404
