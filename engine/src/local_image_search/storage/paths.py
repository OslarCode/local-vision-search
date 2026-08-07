from __future__ import annotations

from pathlib import Path

from local_image_search.config import EngineSettings


def normalize_existing_directory(path: Path | str) -> Path:
    candidate = Path(path).expanduser()

    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"El directorio no existe: {candidate}") from exc
    except OSError as exc:
        raise OSError(f"No se pudo resolver el directorio {candidate}: {exc}") from exc

    if not resolved.is_dir():
        raise NotADirectoryError(f"La ruta no corresponde a un directorio: {resolved}")

    return resolved


def normalize_existing_file(path: Path | str) -> Path:
    candidate = Path(path).expanduser()

    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"El archivo no existe: {candidate}") from exc
    except OSError as exc:
        raise OSError(f"No se pudo resolver el archivo {candidate}: {exc}") from exc

    if not resolved.is_file():
        raise IsADirectoryError(f"La ruta no corresponde a un archivo regular: {resolved}")

    return resolved


def ensure_application_directories(
    settings: EngineSettings,
) -> None:
    directories = (
        settings.data_dir,
        settings.resolved_thumbnail_dir,
        settings.resolved_database_path.parent,
        settings.resolved_vector_index_path.parent,
    )

    for directory in directories:
        try:
            directory.mkdir(
                parents=True,
                exist_ok=True,
                mode=0o700,
            )
        except OSError as exc:
            raise OSError(f"No se pudo crear el directorio local {directory}: {exc}") from exc
