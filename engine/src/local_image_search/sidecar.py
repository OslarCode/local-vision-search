from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import NoReturn


def positive_port(
    value: str,
) -> int:
    try:
        port = int(value)

    except ValueError as exc:
        raise argparse.ArgumentTypeError("El puerto debe ser un número entero.") from exc

    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("El puerto debe estar entre 1 y 65535.")

    return port


def positive_integer(
    value: str,
) -> int:
    try:
        parsed = int(value)

    except ValueError as exc:
        raise argparse.ArgumentTypeError("El valor debe ser un número entero.") from exc

    if parsed <= 0:
        raise argparse.ArgumentTypeError("El valor debe ser superior a cero.")

    return parsed


def absolute_path(
    value: str,
) -> Path:
    path = Path(value).expanduser()

    if not path.is_absolute():
        raise argparse.ArgumentTypeError("La ruta debe ser absoluta.")

    return path.resolve(strict=False)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="local-vision-engine",
        description=("Motor local de Local Vision Search. Escucha exclusivamente en loopback."),
    )

    parser.add_argument(
        "--host",
        default="127.0.0.1",
        choices=[
            "127.0.0.1",
            "localhost",
        ],
    )

    parser.add_argument(
        "--port",
        type=positive_port,
        required=True,
    )

    parser.add_argument(
        "--data-dir",
        type=absolute_path,
        required=True,
    )

    parser.add_argument(
        "--image-model",
        type=absolute_path,
        required=True,
    )

    parser.add_argument(
        "--text-model",
        type=absolute_path,
        required=True,
    )

    parser.add_argument(
        "--tokenizer",
        type=absolute_path,
        required=True,
    )

    parser.add_argument(
        "--embedding-dimensions",
        type=positive_integer,
        default=512,
    )

    parser.add_argument(
        "--runtime-provider",
        choices=[
            "auto",
            "cpu",
            "cuda",
            "coreml",
        ],
        default="auto",
    )

    parser.add_argument(
        "--batch-size",
        type=positive_integer,
        default=32,
    )

    parser.add_argument(
        "--log-level",
        choices=[
            "CRITICAL",
            "ERROR",
            "WARNING",
            "INFO",
            "DEBUG",
        ],
        default="INFO",
    )

    return parser


def read_api_token() -> str:
    token = os.environ.get(
        "LOCAL_SEARCH_API_TOKEN",
        "",
    ).strip()

    if not token:
        raise RuntimeError("LOCAL_SEARCH_API_TOKEN no está configurado.")

    return token


def configure_environment(
    args: argparse.Namespace,
) -> None:
    token = read_api_token()

    os.environ["LOCAL_SEARCH_HOST"] = str(args.host)

    os.environ["LOCAL_SEARCH_PORT"] = str(args.port)

    os.environ["LOCAL_SEARCH_API_TOKEN"] = token

    os.environ["LOCAL_SEARCH_DATA_DIR"] = str(args.data_dir)

    os.environ["LOCAL_SEARCH_IMAGE_MODEL_PATH"] = str(args.image_model)

    os.environ["LOCAL_SEARCH_TEXT_MODEL_PATH"] = str(args.text_model)

    os.environ["LOCAL_SEARCH_TOKENIZER_PATH"] = str(args.tokenizer)

    os.environ["LOCAL_SEARCH_EMBEDDING_DIMENSIONS"] = str(args.embedding_dimensions)

    os.environ["LOCAL_SEARCH_RUNTIME_PROVIDER"] = str(args.runtime_provider)

    os.environ["LOCAL_SEARCH_BATCH_SIZE"] = str(args.batch_size)

    os.environ["LOCAL_SEARCH_LOG_LEVEL"] = str(args.log_level)


def run_server(
    args: argparse.Namespace,
) -> NoReturn:
    configure_environment(args)

    import uvicorn

    from local_image_search.api.app import (
        app,
    )

    config = uvicorn.Config(
        app=app,
        host=str(args.host),
        port=int(args.port),
        log_level=(str(args.log_level).lower()),
        access_log=False,
        server_header=False,
        date_header=False,
        proxy_headers=False,
        reload=False,
        workers=1,
    )

    server = uvicorn.Server(config)

    def request_shutdown() -> None:
        server.should_exit = True

    app.state.shutdown_callback = request_shutdown

    server.run()

    raise SystemExit(0)


def main() -> None:
    parser = build_parser()

    args = parser.parse_args()

    run_server(args)


if __name__ == "__main__":
    main()
