#!/usr/bin/env bash

set -euo pipefail


PROJECT_ROOT="$(
  cd "$(
    dirname "${BASH_SOURCE[0]}"
  )/.." &&
  pwd
)"

VENV_PYTHON="$PROJECT_ROOT/.venv/bin/python"

ENGINE_DIR="$PROJECT_ROOT/engine"

SPEC_FILE="$ENGINE_DIR/packaging/local-vision-engine.spec"

BUILD_DIR="$ENGINE_DIR/build/pyinstaller"

DIST_DIR="$ENGINE_DIR/dist"

TAURI_BIN_DIR="$PROJECT_ROOT/src-tauri/binaries"


if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "ERROR: no existe el Python del entorno virtual:"
  echo "$VENV_PYTHON"
  exit 1
fi


PYTHON_VERSION="$(
  "$VENV_PYTHON" \
    -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
)"


if [[ "$PYTHON_VERSION" != "3.12" ]]; then
  echo "ERROR: el sidecar debe construirse con Python 3.12."
  echo "Versión encontrada: $PYTHON_VERSION"
  exit 1
fi


TARGET_TRIPLE="$(
  rustc --print host-tuple
)"


if [[ -z "$TARGET_TRIPLE" ]]; then
  echo "ERROR: no se pudo determinar el target triple de Rust."
  exit 1
fi


echo "Proyecto:      $PROJECT_ROOT"
echo "Python:        $PYTHON_VERSION"
echo "Target Rust:   $TARGET_TRIPLE"


rm -rf \
  "$BUILD_DIR" \
  "$DIST_DIR"


mkdir -p \
  "$BUILD_DIR" \
  "$DIST_DIR" \
  "$TAURI_BIN_DIR"


"$VENV_PYTHON" \
  -m PyInstaller \
  --noconfirm \
  --clean \
  --workpath "$BUILD_DIR" \
  --distpath "$DIST_DIR" \
  "$SPEC_FILE"


SOURCE_BINARY="$DIST_DIR/local-vision-engine"

TARGET_BINARY="$TAURI_BIN_DIR/local-vision-engine-$TARGET_TRIPLE"


if [[ ! -x "$SOURCE_BINARY" ]]; then
  echo "ERROR: PyInstaller no generó el ejecutable esperado:"
  echo "$SOURCE_BINARY"
  exit 1
fi


install \
  -m 0755 \
  "$SOURCE_BINARY" \
  "$TARGET_BINARY"


echo
echo "Sidecar construido correctamente:"
echo "$TARGET_BINARY"
