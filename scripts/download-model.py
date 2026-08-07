from __future__ import annotations

import hashlib
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL_DIRECTORY = PROJECT_ROOT / "resources" / "models" / "clip-vit-b32"

BASE_URL = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main"

CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ModelFile:
    remote_path: str
    local_name: str
    sha256: str | None


FILES = (
    ModelFile(
        remote_path="onnx/vision_model_quantized.onnx",
        local_name="vision_model_quantized.onnx",
        sha256=("583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"),
    ),
    ModelFile(
        remote_path="onnx/text_model_quantized.onnx",
        local_name="text_model_quantized.onnx",
        sha256=("73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a"),
    ),
    ModelFile(
        remote_path="tokenizer.json",
        local_name="tokenizer.json",
        sha256=None,
    ),
    ModelFile(
        remote_path="tokenizer_config.json",
        local_name="tokenizer_config.json",
        sha256=None,
    ),
    ModelFile(
        remote_path="preprocessor_config.json",
        local_name="preprocessor_config.json",
        sha256=None,
    ),
)


def calculate_sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file_handle:
        while True:
            chunk = file_handle.read(CHUNK_SIZE)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


def download_file(model_file: ModelFile) -> None:
    destination = MODEL_DIRECTORY / model_file.local_name

    temporary = destination.with_suffix(destination.suffix + ".part")

    if destination.exists():
        if model_file.sha256 is None:
            print(f"[exists] {model_file.local_name}")
            return

        current_hash = calculate_sha256(destination)

        if current_hash == model_file.sha256:
            print(f"[verified] {model_file.local_name}")
            return

        print(f"[invalid] {model_file.local_name}: SHA-256 incorrecto")

        destination.unlink()

    url = f"{BASE_URL}/{model_file.remote_path}"

    print(f"[download] {model_file.local_name}")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": ("LocalVisionSearch/0.1 model-bootstrap")},
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=120,
        ) as response:
            with temporary.open("wb") as output:
                shutil.copyfileobj(
                    response,
                    output,
                    length=CHUNK_SIZE,
                )

    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ) as exc:
        temporary.unlink(missing_ok=True)

        raise RuntimeError(f"No se pudo descargar {url}: {exc}") from exc

    if model_file.sha256 is not None:
        downloaded_hash = calculate_sha256(temporary)

        if downloaded_hash != model_file.sha256:
            temporary.unlink(missing_ok=True)

            raise RuntimeError(
                f"SHA-256 incorrecto para "
                f"{model_file.local_name}. "
                f"Esperado: {model_file.sha256}. "
                f"Obtenido: {downloaded_hash}."
            )

    temporary.replace(destination)

    print(f"[ok] {model_file.local_name}")


def main() -> int:
    MODEL_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    try:
        for model_file in FILES:
            download_file(model_file)

    except RuntimeError as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )
        return 1

    print()
    print("Modelo CLIP local preparado correctamente.")
    print(MODEL_DIRECTORY)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
