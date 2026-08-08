from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import (
    Image,
    ImageOps,
    UnidentifiedImageError,
)

PREVIEW_MAX_DIMENSION = 512
PREVIEW_QUALITY = 82


@dataclass(
    frozen=True,
    slots=True,
)
class ImagePreview:
    content: bytes
    width: int
    height: int


def create_image_preview(
    path: Path,
) -> ImagePreview:
    if not path.is_file():
        raise FileNotFoundError(f"La imagen ya no existe: {path}")

    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source)

            original_width, original_height = image.size

            if original_width <= 0 or original_height <= 0:
                raise ValueError("La imagen tiene dimensiones inválidas.")

            if image.mode not in {
                "RGB",
                "RGBA",
            }:
                image = image.convert("RGB")

            image.thumbnail(
                (
                    PREVIEW_MAX_DIMENSION,
                    PREVIEW_MAX_DIMENSION,
                ),
                resample=(Image.Resampling.LANCZOS),
            )

            if image.mode == "RGBA":
                background = Image.new(
                    "RGB",
                    image.size,
                    (20, 22, 26),
                )

                background.paste(
                    image,
                    mask=image.getchannel("A"),
                )

                image = background

            output = BytesIO()

            image.save(
                output,
                format="WEBP",
                quality=PREVIEW_QUALITY,
                method=4,
            )

            return ImagePreview(
                content=output.getvalue(),
                width=original_width,
                height=original_height,
            )

    except UnidentifiedImageError as exc:
        raise ValueError("El archivo no contiene una imagen válida.") from exc

    except OSError as exc:
        raise ValueError(f"No se pudo generar la previsualización de {path}.") from exc
