from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from tokenizers import Tokenizer

CLIP_CONTEXT_LENGTH = 77


Int64Array = NDArray[np.int64]


class ClipTextTokenizer:
    def __init__(
        self,
        tokenizer_path: Path,
    ) -> None:
        if not tokenizer_path.is_file():
            raise FileNotFoundError(f"No existe el tokenizer CLIP: {tokenizer_path}")

        try:
            self._tokenizer = Tokenizer.from_file(str(tokenizer_path))

        except Exception as exc:
            raise RuntimeError(f"No se pudo cargar el tokenizer: {tokenizer_path}") from exc

        self._tokenizer.enable_truncation(
            max_length=(CLIP_CONTEXT_LENGTH),
        )

        self._tokenizer.enable_padding(
            length=CLIP_CONTEXT_LENGTH,
        )

    def encode(
        self,
        texts: list[str],
    ) -> tuple[
        Int64Array,
        Int64Array,
    ]:
        if not texts:
            raise ValueError("Debe proporcionarse al menos un texto.")

        cleaned: list[str] = []

        for text in texts:
            normalized = text.strip()

            if not normalized:
                raise ValueError("Las consultas de texto no pueden estar vacías.")

            cleaned.append(normalized)

        encodings = self._tokenizer.encode_batch(
            cleaned,
            add_special_tokens=True,
        )

        input_ids = np.asarray(
            [encoding.ids for encoding in encodings],
            dtype=np.int64,
        )

        attention_mask = np.asarray(
            [encoding.attention_mask for encoding in encodings],
            dtype=np.int64,
        )

        expected_shape = (
            len(cleaned),
            CLIP_CONTEXT_LENGTH,
        )

        if input_ids.shape != expected_shape:
            raise RuntimeError(f"El tokenizador produjo una forma inesperada: {input_ids.shape}")

        if attention_mask.shape != expected_shape:
            raise RuntimeError(
                f"La máscara de atención produjo una forma inesperada: {attention_mask.shape}"
            )

        return (
            np.ascontiguousarray(
                input_ids,
                dtype=np.int64,
            ),
            np.ascontiguousarray(
                attention_mask,
                dtype=np.int64,
            ),
        )
