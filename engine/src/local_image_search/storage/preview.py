from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from threading import RLock

from PIL import (
    Image,
    ImageOps,
    UnidentifiedImageError,
)

PREVIEW_MAX_DIMENSION = 512
PREVIEW_QUALITY = 82

PREVIEW_CACHE_MAX_ITEMS = 128
PREVIEW_CACHE_MAX_BYTES = 64 * 1024 * 1024


@dataclass(
    frozen=True,
    slots=True,
)
class ImagePreview:
    content: bytes
    width: int
    height: int


@dataclass(
    frozen=True,
    slots=True,
)
class PreviewCacheKey:
    absolute_path: str
    modified_ns: int
    file_size: int


class PreviewCache:
    def __init__(
        self,
        *,
        max_items: int,
        max_bytes: int,
    ) -> None:
        if max_items <= 0:
            raise ValueError("max_items debe ser superior a cero.")

        if max_bytes <= 0:
            raise ValueError("max_bytes debe ser superior a cero.")

        self._max_items = max_items
        self._max_bytes = max_bytes

        self._entries: OrderedDict[
            PreviewCacheKey,
            ImagePreview,
        ] = OrderedDict()

        self._current_bytes = 0

        self._lock = RLock()

    def get(
        self,
        key: PreviewCacheKey,
    ) -> ImagePreview | None:
        with self._lock:
            preview = self._entries.get(key)

            if preview is None:
                return None

            self._entries.move_to_end(key)

            return preview

    def put(
        self,
        key: PreviewCacheKey,
        preview: ImagePreview,
    ) -> None:
        preview_size = len(preview.content)

        if preview_size > self._max_bytes:
            return

        with self._lock:
            previous = self._entries.pop(
                key,
                None,
            )

            if previous is not None:
                self._current_bytes -= len(previous.content)

            self._entries[key] = preview

            self._current_bytes += preview_size

            self._evict_if_needed()

    def clear(
        self,
    ) -> None:
        with self._lock:
            self._entries.clear()

            self._current_bytes = 0

    @property
    def item_count(
        self,
    ) -> int:
        with self._lock:
            return len(self._entries)

    @property
    def current_bytes(
        self,
    ) -> int:
        with self._lock:
            return self._current_bytes

    def _evict_if_needed(
        self,
    ) -> None:
        while len(self._entries) > self._max_items or self._current_bytes > self._max_bytes:
            (
                _,
                removed,
            ) = self._entries.popitem(last=False)

            self._current_bytes -= len(removed.content)


_preview_cache = PreviewCache(
    max_items=(PREVIEW_CACHE_MAX_ITEMS),
    max_bytes=(PREVIEW_CACHE_MAX_BYTES),
)


def _build_cache_key(
    path: Path,
) -> PreviewCacheKey:
    resolved = path.resolve(strict=True)

    stat = resolved.stat()

    return PreviewCacheKey(
        absolute_path=str(resolved),
        modified_ns=stat.st_mtime_ns,
        file_size=stat.st_size,
    )


def create_image_preview(
    path: Path,
) -> ImagePreview:
    if not path.is_file():
        raise FileNotFoundError(f"La imagen ya no existe: {path}")

    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source)

            (
                original_width,
                original_height,
            ) = image.size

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


def get_image_preview(
    path: Path,
) -> ImagePreview:
    try:
        key = _build_cache_key(path)

    except FileNotFoundError as exc:
        raise FileNotFoundError(f"La imagen ya no existe: {path}") from exc

    cached = _preview_cache.get(key)

    if cached is not None:
        return cached

    preview = create_image_preview(path)

    _preview_cache.put(
        key,
        preview,
    )

    return preview


def clear_preview_cache() -> None:
    _preview_cache.clear()


def preview_cache_item_count() -> int:
    return _preview_cache.item_count


def preview_cache_size_bytes() -> int:
    return _preview_cache.current_bytes
