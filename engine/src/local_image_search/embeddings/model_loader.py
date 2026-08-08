from __future__ import annotations

from pathlib import Path
from typing import cast

import numpy as np
import onnxruntime as ort  # type: ignore[import-untyped]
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
        inputs = cast(
            list[object],
            self._session.get_inputs(),
        )

        names: list[str] = []

        for item in inputs:
            name = getattr(
                item,
                "name",
                None,
            )

            if not isinstance(
                name,
                str,
            ):
                raise RuntimeError("ONNX Runtime devolvió una entrada sin nombre válido.")

            names.append(name)

        return tuple(names)

    @property
    def provider(self) -> str:
        providers = cast(
            list[str],
            self._session.get_providers(),
        )

        if not providers:
            return "unknown"

        return str(providers[0])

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
            raw_outputs = self._session.run(
                None,
                filtered,
            )

        except Exception as exc:
            raise RuntimeError(f"Falló la inferencia ONNX: {exc}") from exc

        outputs = [np.asarray(output) for output in raw_outputs]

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
        available_raw = cast(
            list[str],
            ort.get_available_providers(),
        )

        available = set(available_raw)

        normalized = provider.strip().lower()

        if normalized == "auto":
            priorities = (
                "CUDAExecutionProvider",
                "CoreMLExecutionProvider",
                "CPUExecutionProvider",
            )

            selected_providers = [item for item in priorities if item in available]

            if not selected_providers:
                raise RuntimeError("ONNX Runtime no dispone de ningún provider compatible.")

            return selected_providers

        mapping: dict[str, str] = {
            "cpu": ("CPUExecutionProvider"),
            "cuda": ("CUDAExecutionProvider"),
            "coreml": ("CoreMLExecutionProvider"),
        }

        provider_name = mapping.get(normalized)

        if provider_name is None:
            raise ValueError(f"Runtime provider no soportado: {provider}")

        if provider_name not in available:
            raise RuntimeError(
                f"El provider {provider_name} no está disponible en esta instalación."
            )

        return [provider_name]
