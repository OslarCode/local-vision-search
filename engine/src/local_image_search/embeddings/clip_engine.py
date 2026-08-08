from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from local_image_search.contracts.schemas import (
    CropRegion,
)
from local_image_search.embeddings.image_preprocessor import (
    ClipImagePreprocessor,
)
from local_image_search.embeddings.model_loader import (
    OnnxClipModel,
)
from local_image_search.embeddings.text_tokenizer import (
    ClipTextTokenizer,
)

FloatArray = NDArray[np.float32]


def normalize_embeddings(
    embeddings: FloatArray,
) -> FloatArray:
    if embeddings.ndim != 2:
        raise ValueError("Los embeddings deben tener forma [batch, dimensions].")

    norms = np.linalg.norm(
        embeddings,
        axis=1,
        keepdims=True,
    )

    if np.any(norms <= 1e-12):
        raise ValueError("Se ha generado un embedding con norma cero.")

    normalized = embeddings / norms

    return np.ascontiguousarray(
        normalized,
        dtype=np.float32,
    )


class ClipEmbeddingEngine:
    def __init__(
        self,
        *,
        image_model_path: Path,
        text_model_path: Path,
        tokenizer_path: Path,
        provider: str,
        embedding_dimensions: int = 512,
    ) -> None:
        if embedding_dimensions <= 0:
            raise ValueError("embedding_dimensions debe ser positivo.")

        self._embedding_dimensions = embedding_dimensions

        self._image_preprocessor = ClipImagePreprocessor()

        self._tokenizer = ClipTextTokenizer(tokenizer_path)

        self._image_model = OnnxClipModel(
            model_path=image_model_path,
            provider=provider,
            embedding_dimensions=(embedding_dimensions),
        )

        self._text_model = OnnxClipModel(
            model_path=text_model_path,
            provider=provider,
            embedding_dimensions=(embedding_dimensions),
        )

    @property
    def dimensions(self) -> int:
        return self._embedding_dimensions

    @property
    def image_provider(self) -> str:
        return self._image_model.provider

    @property
    def text_provider(self) -> str:
        return self._text_model.provider

    def embed_image(
        self,
        path: Path,
        *,
        crop: CropRegion | None = None,
    ) -> FloatArray:
        tensor = self._image_preprocessor.preprocess(
            path,
            crop=crop,
        )

        pixel_values = np.expand_dims(
            tensor,
            axis=0,
        ).astype(
            np.float32,
            copy=False,
        )

        embeddings = self._image_model.run(
            {
                "pixel_values": (pixel_values),
            }
        )

        return normalize_embeddings(embeddings)

    def embed_images(
        self,
        paths: list[Path],
    ) -> FloatArray:
        if not paths:
            raise ValueError("Debe proporcionarse al menos una imagen.")

        tensors = [self._image_preprocessor.preprocess(path) for path in paths]

        pixel_values = np.stack(
            tensors,
            axis=0,
        ).astype(
            np.float32,
            copy=False,
        )

        embeddings = self._image_model.run(
            {
                "pixel_values": (pixel_values),
            }
        )

        return normalize_embeddings(embeddings)

    def embed_texts(
        self,
        texts: list[str],
    ) -> FloatArray:
        (
            input_ids,
            attention_mask,
        ) = self._tokenizer.encode(texts)

        embeddings = self._text_model.run(
            {
                "input_ids": (input_ids),
                "attention_mask": (attention_mask),
            }
        )

        return normalize_embeddings(embeddings)
