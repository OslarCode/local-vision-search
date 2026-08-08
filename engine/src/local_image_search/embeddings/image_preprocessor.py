from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps

from local_image_search.contracts.schemas import (
    CropRegion,
)

CLIP_IMAGE_SIZE = 224

CLIP_MEAN = np.asarray(
    [
        0.48145466,
        0.4578275,
        0.40821073,
    ],
    dtype=np.float32,
)

CLIP_STD = np.asarray(
    [
        0.26862954,
        0.26130258,
        0.27577711,
    ],
    dtype=np.float32,
)


FloatArray = NDArray[np.float32]


class ClipImagePreprocessor:
    def preprocess(
        self,
        path: Path,
        *,
        crop: CropRegion | None = None,
    ) -> FloatArray:
        try:
            with Image.open(path) as source:
                image = ImageOps.exif_transpose(source).convert("RGB")

                if crop is not None:
                    image = self._apply_crop(
                        image,
                        crop,
                    )

                processed = self._resize_and_crop(image)

        except (OSError, ValueError) as exc:
            raise ValueError(f"No se pudo preparar la imagen para CLIP: {path}") from exc

        array = np.asarray(
            processed,
            dtype=np.float32,
        )

        array /= np.float32(255.0)

        array = (array - CLIP_MEAN) / CLIP_STD

        array = np.transpose(
            array,
            (2, 0, 1),
        )

        return np.ascontiguousarray(
            array,
            dtype=np.float32,
        )

    @staticmethod
    def _apply_crop(
        image: Image.Image,
        crop: CropRegion,
    ) -> Image.Image:
        image_width, image_height = image.size

        right = crop.x + crop.width
        bottom = crop.y + crop.height

        if (
            crop.x >= image_width
            or crop.y >= image_height
            or right > image_width
            or bottom > image_height
        ):
            raise ValueError("La región de recorte queda fuera de los límites de la imagen.")

        return image.crop(
            (
                crop.x,
                crop.y,
                right,
                bottom,
            )
        )

    @staticmethod
    def _resize_and_crop(
        image: Image.Image,
    ) -> Image.Image:
        width, height = image.size

        if width <= 0 or height <= 0:
            raise ValueError("La imagen tiene dimensiones inválidas.")

        scale = CLIP_IMAGE_SIZE / min(width, height)

        resized_width = max(
            CLIP_IMAGE_SIZE,
            round(width * scale),
        )

        resized_height = max(
            CLIP_IMAGE_SIZE,
            round(height * scale),
        )

        resized = image.resize(
            (
                resized_width,
                resized_height,
            ),
            resample=(Image.Resampling.BICUBIC),
        )

        left = (resized_width - CLIP_IMAGE_SIZE) // 2

        top = (resized_height - CLIP_IMAGE_SIZE) // 2

        return resized.crop(
            (
                left,
                top,
                left + CLIP_IMAGE_SIZE,
                top + CLIP_IMAGE_SIZE,
            )
        )
