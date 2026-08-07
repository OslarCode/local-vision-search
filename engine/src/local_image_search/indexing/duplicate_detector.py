from __future__ import annotations

import hashlib
from pathlib import Path

HASH_CHUNK_SIZE = 1024 * 1024


def calculate_sha256(
    path: Path,
    *,
    max_size_bytes: int,
) -> str:
    try:
        stat_result = path.stat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"El archivo no existe: {path}") from exc
    except PermissionError as exc:
        raise PermissionError(f"No hay permisos para leer el archivo: {path}") from exc
    except OSError as exc:
        raise OSError(f"No se pudo inspeccionar {path}: {exc}") from exc

    if not path.is_file():
        raise ValueError(f"La ruta no corresponde a un archivo regular: {path}")

    if stat_result.st_size > max_size_bytes:
        raise ValueError(
            f"El archivo supera el tamaño máximo permitido ({max_size_bytes} bytes): {path}"
        )

    digest = hashlib.sha256()

    try:
        with path.open("rb") as file_handle:
            while True:
                chunk = file_handle.read(HASH_CHUNK_SIZE)

                if not chunk:
                    break

                digest.update(chunk)

    except PermissionError as exc:
        raise PermissionError(f"No hay permisos para leer el archivo: {path}") from exc
    except OSError as exc:
        raise OSError(f"Error leyendo el archivo {path}: {exc}") from exc

    return digest.hexdigest()
