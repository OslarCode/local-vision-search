from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from local_image_search.contracts.schemas import (
    ErrorCode,
    IndexingFailure,
)


@dataclass(frozen=True, slots=True)
class DiscoveredImage:
    path: Path


ScanItem = DiscoveredImage | IndexingFailure


class ImageScanner:
    def __init__(
        self,
        *,
        allowed_extensions: frozenset[str],
        recursive: bool,
        follow_symlinks: bool,
    ) -> None:
        self._allowed_extensions = allowed_extensions
        self._recursive = recursive
        self._follow_symlinks = follow_symlinks

    def scan(self, root: Path) -> Iterator[ScanItem]:
        if not root.exists():
            yield IndexingFailure(
                path=root,
                code=ErrorCode.DIRECTORY_NOT_FOUND,
                message=f"El directorio no existe: {root}",
            )
            return

        if not root.is_dir():
            yield IndexingFailure(
                path=root,
                code=ErrorCode.DIRECTORY_NOT_FOUND,
                message=f"La ruta no es un directorio: {root}",
            )
            return

        directories: list[Path] = [root]
        visited: set[tuple[int, int]] = set()

        while directories:
            directory = directories.pop()

            identity = self._directory_identity(directory)

            if identity is not None:
                if identity in visited:
                    continue

                visited.add(identity)

            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        yield from self._process_entry(
                            entry=entry,
                            directories=directories,
                        )

            except PermissionError:
                yield IndexingFailure(
                    path=directory,
                    code=ErrorCode.PERMISSION_DENIED,
                    message=(f"No hay permisos para explorar el directorio: {directory}"),
                )

            except FileNotFoundError:
                yield IndexingFailure(
                    path=directory,
                    code=ErrorCode.DIRECTORY_NOT_FOUND,
                    message=(f"El directorio desapareció durante la exploración: {directory}"),
                )

            except OSError as exc:
                yield IndexingFailure(
                    path=directory,
                    code=ErrorCode.INDEXING_FAILED,
                    message=(f"No se pudo explorar {directory}: {exc}"),
                )

    def _process_entry(
        self,
        *,
        entry: os.DirEntry[str],
        directories: list[Path],
    ) -> Iterator[ScanItem]:
        path = Path(entry.path)

        try:
            if entry.is_symlink():
                if not self._follow_symlinks:
                    return

            if entry.is_dir(follow_symlinks=self._follow_symlinks):
                if self._recursive:
                    directories.append(path)

                return

            if not entry.is_file(follow_symlinks=self._follow_symlinks):
                return

        except PermissionError:
            yield IndexingFailure(
                path=path,
                code=ErrorCode.PERMISSION_DENIED,
                message=f"No se puede acceder a la ruta: {path}",
            )
            return

        except OSError as exc:
            yield IndexingFailure(
                path=path,
                code=ErrorCode.INDEXING_FAILED,
                message=f"No se pudo inspeccionar {path}: {exc}",
            )
            return

        extension = path.suffix.lower().lstrip(".")

        if extension not in self._allowed_extensions:
            return

        try:
            resolved = path.resolve(strict=True)
        except (FileNotFoundError, RuntimeError):
            yield IndexingFailure(
                path=path,
                code=ErrorCode.FILE_NOT_FOUND,
                message=(f"El archivo desapareció o forma parte de un enlace circular: {path}"),
            )
            return
        except PermissionError:
            yield IndexingFailure(
                path=path,
                code=ErrorCode.PERMISSION_DENIED,
                message=f"No se puede resolver la ruta: {path}",
            )
            return
        except OSError as exc:
            yield IndexingFailure(
                path=path,
                code=ErrorCode.INDEXING_FAILED,
                message=f"No se pudo resolver {path}: {exc}",
            )
            return

        yield DiscoveredImage(path=resolved)

    @staticmethod
    def _directory_identity(
        directory: Path,
    ) -> tuple[int, int] | None:
        try:
            stat_result = directory.stat()

            return (
                stat_result.st_dev,
                stat_result.st_ino,
            )
        except OSError:
            return None
