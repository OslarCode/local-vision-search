from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

ENGINE_SRC = PROJECT_ROOT / "engine" / "src"

sys.path.insert(
    0,
    str(ENGINE_SRC),
)


from local_image_search.embeddings import (  # noqa: E402
    ClipEmbeddingEngine,
)

MODEL_DIR = PROJECT_ROOT / "resources" / "models" / "clip-vit-b32"


def main() -> int:
    try:
        engine = ClipEmbeddingEngine(
            image_model_path=(MODEL_DIR / ("vision_model_quantized.onnx")),
            text_model_path=(MODEL_DIR / ("text_model_quantized.onnx")),
            tokenizer_path=(MODEL_DIR / "tokenizer.json"),
            provider="auto",
            embedding_dimensions=512,
        )

        vectors = engine.embed_texts(
            [
                ("a photograph of a cat"),
                ("a red sports car"),
            ]
        )

    except Exception as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )

        return 1

    print("CLIP cargado correctamente.")

    print(f"Vision provider: {engine.image_provider}")

    print(f"Text provider: {engine.text_provider}")

    print(f"Text embedding shape: {vectors.shape}")

    norms = [float((vector**2).sum() ** 0.5) for vector in vectors]

    print(
        "Normas:",
        norms,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
