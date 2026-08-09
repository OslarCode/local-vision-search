# Local Vision Search

Local Vision Search es una aplicación de escritorio privada para Linux que permite indexar y buscar imágenes almacenadas localmente mediante similitud visual y búsqueda semántica por texto.

La aplicación funciona íntegramente en el equipo del usuario. Las imágenes utilizadas para indexación y búsqueda no se envían a motores de búsqueda externos ni a servicios de inteligencia artificial remotos.

## Características

- Indexación recursiva de carpetas locales.
- Búsqueda de imágenes visualmente similares.
- Búsqueda semántica mediante texto.
- Búsqueda utilizando una imagen como consulta.
- Generación local de embeddings con CLIP.
- Inferencia local mediante ONNX Runtime.
- Índice vectorial FAISS.
- Persistencia de metadatos mediante SQLite.
- Detección de imágenes duplicadas mediante SHA-256.
- Gestión de imágenes modificadas y eliminadas.
- Recuperación automática de índices FAISS dañados o desaparecidos.
- Caché local de previews.
- Cancelación segura de trabajos de indexación.
- Ejecución del engine como sidecar gestionado por Tauri.
- API expuesta únicamente sobre loopback.
- Token local generado para autenticar la comunicación entre frontend y engine.
- Aplicación de escritorio instalable mediante RPM.

## Arquitectura

```text
┌──────────────────────────────────────────┐
│             Tauri Desktop UI             │
│          TypeScript + HTML + CSS         │
└───────────────────┬──────────────────────┘
                    │
                    │ HTTP local autenticado
                    ▼
┌──────────────────────────────────────────┐
│             Python Engine                │
│               FastAPI                    │
├──────────────────────────────────────────┤
│ Indexación                               │
│ CLIP / ONNX Runtime                      │
│ Búsqueda semántica                       │
│ Gestión de previews                      │
│ Recuperación e integridad                │
└───────────────┬───────────┬──────────────┘
                │           │
                ▼           ▼
             SQLite       FAISS
```

## Stack tecnológico

### Desktop

- Tauri 2
- Rust
- TypeScript
- Vite
- HTML5
- CSS

### Engine

- Python 3.12
- FastAPI
- Uvicorn
- ONNX Runtime
- FAISS
- NumPy
- Pillow
- SQLite / aiosqlite

### Calidad

- pytest
- mypy
- Ruff
- Cargo Clippy
- TypeScript compiler

## Privacidad

Local Vision Search está diseñado siguiendo un modelo local-first.

El engine escucha exclusivamente sobre una dirección loopback:

```text
127.0.0.1
```

No debe exponerse mediante:

```text
0.0.0.0
```

La aplicación utiliza un token local aleatorio para proteger las llamadas entre Tauri y el engine.

Las imágenes indexadas, los embeddings, los metadatos y el índice vectorial permanecen en el ordenador del usuario.

La versión base no realiza búsquedas inversas sobre Internet.

## Almacenamiento

En Linux, los datos persistentes de la aplicación se almacenan bajo:

```text
~/.local/share/com.localvisionsearch.app
```

Entre otros elementos pueden almacenarse:

```text
database.sqlite3
vectors.faiss
thumbnails/
cachés de WebKit
```

Los archivos originales permanecen en sus carpetas de origen y no son copiados a la base de datos.

## Desarrollo

Instalar dependencias JavaScript:

```bash
pnpm install
```

Activar el entorno Python:

```bash
source .venv/bin/activate
```

Ejecutar verificaciones del engine:

```bash
cd engine

python -m ruff check src tests
python -m mypy src
python -m pytest
```

Verificar frontend:

```bash
pnpm typecheck
pnpm build
```

Verificar Rust:

```bash
cd src-tauri

cargo check
cargo clippy --all-targets --all-features -- -D warnings
```

## Desarrollo de escritorio

Reconstruir el sidecar:

```bash
./scripts/build-sidecar.sh
```

Ejecutar la aplicación en desarrollo:

```bash
pnpm dev:desktop
```

## Build de producción

Construir el sidecar:

```bash
./scripts/build-sidecar.sh
```

Generar un RPM:

```bash
pnpm tauri build --bundles rpm
```

El paquete resultante se genera bajo:

```text
src-tauri/target/release/bundle/rpm/
```

## Estado de la versión base

La versión `0.1.0` incluye y ha validado:

```text
Indexación local                  OK
Búsqueda por texto                OK
Búsqueda por imagen               OK
CLIP / ONNX Runtime               OK
FAISS                             OK
SQLite                            OK
Detección de duplicados           OK
Actualización de imágenes         OK
Eliminación de imágenes           OK
Recuperación de FAISS             OK
Cancelación segura                OK
Persistencia                      OK
Sidecar Tauri                     OK
Build frontend                    OK
Build Rust                        OK
Paquete RPM                       OK
Instalación Fedora                OK
Apagado sin procesos huérfanos    OK
```

La batería final del engine alcanzó 50 tests satisfactorios.

## Limitaciones de la versión 0.1.0

La búsqueda se realiza únicamente contra las imágenes indexadas localmente.

No se realiza:

```text
Google Lens
Yandex Images
Bing Visual Search
crawling global de Internet
```

Una futura versión podría incorporar indexación privada de fuentes web seleccionadas manteniendo las imágenes de consulta dentro del equipo.

## Licencia

La licencia del proyecto debe definirse explícitamente antes de distribuirlo públicamente como software reutilizable por terceros.
