from __future__ import annotations

from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all,
    collect_dynamic_libs,
    collect_submodules,
)


SPEC_DIR = Path(
    SPECPATH
).resolve()

ENGINE_ROOT = (
    SPEC_DIR
    .parent
)

SOURCE_ROOT = (
    ENGINE_ROOT
    / "src"
)


datas: list[tuple[str, str]] = []

binaries: list[
    tuple[str, str]
] = []

hiddenimports: list[str] = []


onnx_datas, onnx_binaries, onnx_hidden = (
    collect_all(
        "onnxruntime"
    )
)

datas += onnx_datas
binaries += onnx_binaries
hiddenimports += onnx_hidden


faiss_datas, faiss_binaries, faiss_hidden = (
    collect_all(
        "faiss"
    )
)

datas += faiss_datas
binaries += faiss_binaries
hiddenimports += faiss_hidden


tokenizers_binaries = (
    collect_dynamic_libs(
        "tokenizers"
    )
)

binaries += tokenizers_binaries


hiddenimports += (
    collect_submodules(
        "uvicorn"
    )
)

hiddenimports += (
    collect_submodules(
        "fastapi"
    )
)


analysis = Analysis(
    [
        str(
            SPEC_DIR
            / "sidecar_entry.py"
        )
    ],
    pathex=[
        str(SOURCE_ROOT)
    ],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(
        set(hiddenimports)
    ),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
    ],
    noarchive=False,
    optimize=1,
)


pyz = PYZ(
    analysis.pure
)


executable = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="local-vision-engine",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
