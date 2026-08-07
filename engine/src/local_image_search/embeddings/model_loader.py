from __future__ import annotations

from pathlib import Path

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

FloatArray = NDArray[np.float32]


class OnnxClipModel:
    def __init__(
        self,
        *,
        model_path: Path,
        provider: str,
        embedding_dimensions: int,
    ) -> None:
        if embedding_dimensions <= 0:
            raise ValueError("embedding_dimensions debe ser positivo.")

        if not model_path.is_file():
            raise FileNotFoundError(f"No existe el modelo ONNX: {model_path}")

        self._embedding_dimensions = embedding_dimensions

        providers = self._resolve_providers(provider)

        options = ort.SessionOptions()

        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

        try:
            self._session = ort.InferenceSession(
                str(model_path),
                sess_options=options,
                providers=providers,
            )

        except Exception as exc:
            raise RuntimeError(f"No se pudo cargar el modelo ONNX {model_path}: {exc}") from exc

    @property
    def input_names(
        self,
    ) -> tuple[str, ...]:
        return tuple(item.name for item in self._session.get_inputs())

    @property
    def provider(self) -> str:
        providers = self._session.get_providers()

        if not providers:
            return "unknown"

        return providers[0]

    def run(
        self,
        feeds: dict[
            str,
            np.ndarray,
        ],
    ) -> FloatArray:
        expected_inputs = set(self.input_names)

        filtered = {name: value for name, value in feeds.items() if name in expected_inputs}

        missing = expected_inputs - set(filtered)

        if missing:
            raise RuntimeError("Faltan entradas ONNX requeridas: " + ", ".join(sorted(missing)))

        try:
            outputs = self._session.run(
                None,
                filtered,
            )

        except Exception as exc:
            raise RuntimeError(f"Falló la inferencia ONNX: {exc}") from exc

        return self._find_embedding(outputs)

    def _find_embedding(
        self,
        outputs: list[np.ndarray],
    ) -> FloatArray:
        candidates: list[np.ndarray] = []

        for output in outputs:
            array = np.asarray(output)

            if array.ndim == 2 and array.shape[1] == self._embedding_dimensions:
                candidates.append(array)

        if len(candidates) != 1:
            shapes = [tuple(np.asarray(item).shape) for item in outputs]

            raise RuntimeError(
                "No se pudo identificar "
                "de forma inequívoca el "
                "embedding CLIP. "
                "Outputs recibidos: "
                f"{shapes}"
            )

        return np.ascontiguousarray(
            candidates[0],
            dtype=np.float32,
        )

    @staticmethod
    def _resolve_providers(
        provider: str,
    ) -> list[str]:
        available = set(ort.get_available_providers())

        normalized = provider.strip().lower()

        if normalized == "auto":
            priorities = (
                "CUDAExecutionProvider",
                "CoreMLExecutionProvider",
                "CPUExecutionProvider",
            )

            selected = [item for item in priorities if item in available]

            if not selected:
                raise RuntimeError("ONNX Runtime no dispone de ningún provider compatible.")

            return selected

        mapping = {
            "cpu": ("CPUExecutionProvider"),
            "cuda": ("CUDAExecutionProvider"),
            "coreml": ("CoreMLExecutionProvider"),
        }

        selected = mapping.get(normalized)

        if selected is None:
            raise ValueError(f"Runtime provider no soportado: {provider}")

        if selected not in available:
            raise RuntimeError(f"El provider {selected} no está disponible en esta instalación.")

        return [selected]
