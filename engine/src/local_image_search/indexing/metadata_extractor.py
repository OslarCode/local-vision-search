from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from local_image_search.contracts.schemas import (
    ImageDimensions,
    ImageExtension,
    ImageFormat,
)

FORMAT_MAPPING: dict[str, ImageFormat] = {
    "JPEG": ImageFormat.JPEG,
    "PNG": ImageFormat.PNG,
    "WEBP": ImageFormat.WEBP,
    "GIF": ImageFormat.GIF,
    "BMP": ImageFormat.BMP,
}

MIME_MAPPING: dict[ImageFormat, str] = {
    ImageFormat.JPEG: "image/jpeg",
    ImageFormat.PNG: "image/png",
    ImageFormat.WEBP: "image/webp",
    ImageFormat.GIF: "image/gif",
    ImageFormat.BMP: "image/bmp",
}

EXTENSION_MAPPING: dict[str, ImageExtension] = {
    "jpg": ImageExtension.JPG,
    "jpeg": ImageExtension.JPEG,
    "png": ImageExtension.PNG,
    "webp": ImageExtension.WEBP,
    "gif": ImageExtension.GIF,
    "bmp": ImageExtension.BMP,
}


@dataclass(frozen=True, slots=True)
class ExtractedImageMetadata:
    absolute_path: Path

    file_name: str

    extension: ImageExtension
    format: ImageFormat
    mime_type: str

    dimensions: ImageDimensions

    file_size_bytes: int

    modified_at: datetime
    modified_ns: int

    created_at: datetime | None


class InvalidImageError(ValueError):
    pass


class UnsupportedImageError(ValueError):
    pass


class ImageTooLargeError(ValueError):
    pass


class ImageMetadataExtractor:
    def __init__(
        self,
        *,
        max_size_bytes: int,
    ) -> None:
        if max_size_bytes <= 0:
            raise ValueError("max_size_bytes debe ser superior a cero.")

        self._max_size_bytes = max_size_bytes

    def extract(
        self,
        path: Path,
    ) -> ExtractedImageMetadata:
        try:
            resolved = path.resolve(strict=True)
            stat_result = resolved.stat()

        except FileNotFoundError as exc:
            raise FileNotFoundError(f"El archivo no existe: {path}") from exc

        except PermissionError as exc:
            raise PermissionError(f"No hay permisos para acceder a {path}") from exc

        except OSError as exc:
            raise OSError(f"No se pudo inspeccionar {path}: {exc}") from exc

        if not resolved.is_file():
            raise InvalidImageError(f"La ruta no es un archivo regular: {resolved}")

        if stat_result.st_size > self._max_size_bytes:
            raise ImageTooLargeError(
                f"La imagen supera el límite de {self._max_size_bytes} bytes: {resolved}"
            )

        extension_value = resolved.suffix.lower().lstrip(".")

        try:
            extension = EXTENSION_MAPPING[extension_value]
        except KeyError as exc:
            raise UnsupportedImageError(
                f"Extensión de imagen no soportada: {resolved.suffix}"
            ) from exc

        detected_format = self._verify_image(resolved)

        try:
            image_format = FORMAT_MAPPING[detected_format]
        except KeyError as exc:
            raise UnsupportedImageError(f"Formato real no soportado: {detected_format}") from exc

        width, height = self._read_dimensions(resolved)

        if width <= 0 or height <= 0:
            raise InvalidImageError(f"Dimensiones inválidas en {resolved}: {width}x{height}")

        created_at = self._extract_creation_time(stat_result)

        return ExtractedImageMetadata(
            absolute_path=resolved,
            file_name=resolved.name,
            extension=extension,
            format=image_format,
            mime_type=MIME_MAPPING[image_format],
            dimensions=ImageDimensions(
                width=width,
                height=height,
            ),
            file_size_bytes=stat_result.st_size,
            modified_at=datetime.fromtimestamp(
                stat_result.st_mtime,
                tz=UTC,
            ),
            modified_ns=stat_result.st_mtime_ns,
            created_at=created_at,
        )

    @staticmethod
    def _verify_image(path: Path) -> str:
        try:
            with Image.open(path) as image:
                detected_format = image.format

                image.verify()

        except UnidentifiedImageError as exc:
            raise InvalidImageError(
                f"El archivo no contiene una imagen reconocible: {path}"
            ) from exc

        except Image.DecompressionBombError as exc:
            raise InvalidImageError(
                f"La imagen excede los límites seguros de decodificación: {path}"
            ) from exc

        except (OSError, SyntaxError, ValueError) as exc:
            raise InvalidImageError(
                f"La imagen está dañada o no puede decodificarse: {path}"
            ) from exc

        if detected_format is None:
            raise InvalidImageError(f"No se pudo determinar el formato real: {path}")

        return detected_format.upper()

    @staticmethod
    def _read_dimensions(
        path: Path,
    ) -> tuple[int, int]:
        try:
            with Image.open(path) as image:
                width, height = image.size

                return int(width), int(height)

        except Image.DecompressionBombError as exc:
            raise InvalidImageError(
                f"La imagen excede los límites seguros de decodificación: {path}"
            ) from exc

        except (OSError, ValueError) as exc:
            raise InvalidImageError(f"No se pudieron leer las dimensiones de {path}") from exc

    @staticmethod
    def _extract_creation_time(
        stat_result: object,
    ) -> datetime | None:
        birth_time = getattr(
            stat_result,
            "st_birthtime",
            None,
        )

        if birth_time is None:
            return None

        return datetime.fromtimestamp(
            birth_time,
            tz=UTC,
        )
