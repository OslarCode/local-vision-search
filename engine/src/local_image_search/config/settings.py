from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def get_default_data_dir() -> Path:
    xdg_data_home = os.environ.get("XDG_DATA_HOME")

    if xdg_data_home:
        return Path(xdg_data_home).expanduser() / "local-vision-search"

    return Path.home() / ".local" / "share" / "local-vision-search"


def get_default_model_dir() -> Path:
    return PROJECT_ROOT / "resources" / "models" / "clip-vit-b32"


def get_default_image_model_path() -> Path:
    return get_default_model_dir() / "vision_model_quantized.onnx"


def get_default_text_model_path() -> Path:
    return get_default_model_dir() / "text_model_quantized.onnx"


def get_default_tokenizer_path() -> Path:
    return get_default_model_dir() / "tokenizer.json"


class EngineSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="LOCAL_SEARCH_",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    env: str = "development"

    log_level: str = "INFO"

    host: str = "127.0.0.1"

    port: int = Field(
        default=8765,
        ge=1,
        le=65535,
    )

    api_token: str | None = None

    data_dir: Path = Field(default_factory=get_default_data_dir)

    database_path: Path | None = None

    vector_index_path: Path | None = None

    thumbnail_dir: Path | None = None

    max_image_size_bytes: int = Field(
        default=536_870_912,
        gt=0,
    )

    allowed_extensions: str = "jpg,jpeg,png,webp,gif,bmp"

    follow_symlinks: bool = False

    worker_count: int = Field(
        default=0,
        ge=0,
    )

    max_decode_concurrency: int = Field(
        default=4,
        ge=1,
        le=64,
    )

    model_kind: str = "clip_vit_b32"

    model_version: str = "clip-vit-base-patch32-quantized-v1"

    model_dir: Path = Field(default_factory=get_default_model_dir)

    image_model_path: Path = Field(default_factory=(get_default_image_model_path))

    text_model_path: Path = Field(default_factory=(get_default_text_model_path))

    tokenizer_path: Path = Field(default_factory=(get_default_tokenizer_path))

    embedding_dimensions: int = Field(
        default=512,
        gt=0,
    )

    runtime_provider: str = "auto"

    model_quantized: bool = True

    batch_size: int = Field(
        default=32,
        ge=1,
        le=256,
    )

    vector_index_kind: str = "flat_ip"

    @field_validator("host")
    @classmethod
    def validate_host(
        cls,
        value: str,
    ) -> str:
        normalized = value.strip().lower()

        allowed = {
            "127.0.0.1",
            "localhost",
        }

        if normalized not in allowed:
            raise ValueError("El engine solamente puede escuchar en 127.0.0.1 o localhost.")

        return normalized

    @field_validator("data_dir")
    @classmethod
    def normalize_data_dir(
        cls,
        value: Path,
    ) -> Path:
        return value.expanduser().resolve(strict=False)

    @field_validator(
        "database_path",
        "vector_index_path",
        "thumbnail_dir",
    )
    @classmethod
    def normalize_optional_path(
        cls,
        value: Path | None,
    ) -> Path | None:
        if value is None:
            return None

        return value.expanduser().resolve(strict=False)

    @field_validator(
        "model_dir",
        "image_model_path",
        "text_model_path",
        "tokenizer_path",
    )
    @classmethod
    def normalize_model_path(
        cls,
        value: Path,
    ) -> Path:
        return value.expanduser().resolve(strict=False)

    @property
    def resolved_database_path(
        self,
    ) -> Path:
        return self.database_path or self.data_dir / "database.sqlite3"

    @property
    def resolved_vector_index_path(
        self,
    ) -> Path:
        return self.vector_index_path or self.data_dir / "vectors.faiss"

    @property
    def resolved_thumbnail_dir(
        self,
    ) -> Path:
        return self.thumbnail_dir or self.data_dir / "thumbnails"

    @property
    def extension_set(
        self,
    ) -> frozenset[str]:
        extensions = {
            value.strip().lower().lstrip(".")
            for value in (self.allowed_extensions.split(","))
            if value.strip()
        }

        if not extensions:
            raise ValueError("LOCAL_SEARCH_ALLOWED_EXTENSIONS no puede estar vacío.")

        return frozenset(extensions)

    @property
    def resolved_worker_count(
        self,
    ) -> int:
        if self.worker_count > 0:
            return self.worker_count

        cpu_count = os.cpu_count() or 1

        return max(
            1,
            min(cpu_count, 8),
        )


@lru_cache(maxsize=1)
def get_settings() -> EngineSettings:
    return EngineSettings()
