from __future__ import annotations

import os
from pathlib import Path

import faiss


def save_faiss_index_atomic(
    index: faiss.Index,
    destination: Path,
) -> None:
    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    temporary = destination.with_suffix(destination.suffix + ".tmp")

    try:
        faiss.write_index(
            index,
            str(temporary),
        )

        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())

        temporary.replace(destination)

    except Exception:
        temporary.unlink(missing_ok=True)

        raise
