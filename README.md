# Local Vision Search

**Private, local-first semantic image search for Linux.**

Local Vision Search is a desktop application for indexing and searching image collections directly on your computer using visual similarity and natural-language queries.

It combines **Tauri**, **CLIP**, **ONNX Runtime**, **FAISS** and **SQLite** to provide semantic image search without uploading your image collection or search queries to external AI or image-search services.

> Local processing. Local storage. No cloud required.

## Features

- Search images using natural-language descriptions.
- Find visually similar images using another image as the query.
- Recursively index local directories.
- Generate CLIP embeddings entirely on-device.
- Perform vector similarity searches using FAISS.
- Store image metadata locally using SQLite.
- Detect duplicate images using SHA-256.
- Detect and reconcile modified or deleted files.
- Automatically recover missing or corrupted vector indexes.
- Generate and cache local image previews.
- Cancel indexing operations safely.
- Run the Python engine as a Tauri-managed sidecar.
- Restrict the internal API to the local loopback interface.
- Authenticate communication between the desktop application and engine using a per-session token.

## Privacy by design

Local Vision Search was designed around a local-first architecture.

Your original images are not uploaded to Google, Yandex, Bing, OpenAI, Hugging Face or other external image-search or AI services.

Image embeddings, text embeddings, metadata and vector indexes are generated and stored locally.

The internal engine listens exclusively on:

```text
127.0.0.1
```

and requests between the Tauri application and the Python engine require a locally generated authentication token.

Local Vision Search `0.1.0` does **not** perform reverse-image searches across the public Internet.

## How it works

```text
                     Local Vision Search

┌──────────────────────────────────────────────────────┐
│                  Tauri Desktop UI                    │
│             TypeScript · HTML · CSS                  │
└─────────────────────────┬────────────────────────────┘
                          │
                          │ Authenticated local HTTP
                          ▼
┌──────────────────────────────────────────────────────┐
│                    Python Engine                     │
│                       FastAPI                        │
├──────────────────────────────────────────────────────┤
│                                                      │
│  Image ingestion      CLIP embeddings                │
│  Semantic search      Preview generation             │
│  Index recovery       File reconciliation            │
│                                                      │
└──────────────────┬───────────────────┬───────────────┘
                   │                   │
                   ▼                   ▼
                SQLite              FAISS
              Metadata           Vector index
```

The desktop application manages the lifecycle of the local Python engine.

Images are scanned and processed locally. CLIP generates normalized embeddings through ONNX Runtime, FAISS performs vector similarity searches, and SQLite maintains persistent metadata and the relationship between indexed images and vector IDs.

For implementation details, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Search modes

### Text search

Describe what you are looking for using natural language.

Examples:

```text
a dog running on the beach
a red sports car
mountains covered in snow
a person standing beside a lake
```

The text is converted into a CLIP embedding and compared with the vectors generated from your indexed images.

### Image search

Select an image from your computer and use it as the search query.

Local Vision Search generates its embedding and retrieves the most visually similar images from the indexed collection.

The query image remains on your computer.

## Technology

| Layer            | Technology             |
| ---------------- | ---------------------- |
| Desktop          | Tauri 2                |
| Native runtime   | Rust                   |
| Frontend         | TypeScript, HTML5, CSS |
| Build tooling    | Vite, pnpm             |
| Engine           | Python 3.12            |
| Local API        | FastAPI / Uvicorn      |
| AI model         | CLIP                   |
| Inference        | ONNX Runtime           |
| Vector search    | FAISS                  |
| Metadata         | SQLite / aiosqlite     |
| Image processing | Pillow / NumPy         |
| Python testing   | pytest                 |
| Python linting   | Ruff                   |
| Python typing    | mypy                   |
| Rust validation  | Cargo / Clippy         |

## Data storage

On Linux, application data is stored under:

```text
~/.local/share/com.localvisionsearch.app
```

The directory can contain data such as:

```text
database.sqlite3
vectors.faiss
thumbnails/
WebKit cache data
```

The original images remain in their source directories.

Local Vision Search does not copy your original image collection into its database.

## Reliability

The application includes mechanisms to maintain consistency between SQLite and FAISS.

The integrity subsystem can detect conditions including:

- missing vector indexes;
- corrupted FAISS indexes;
- invalid dimensions;
- missing vector IDs;
- orphaned vector IDs;
- duplicate IDs;
- inconsistencies between SQLite and FAISS.

Index reconstruction uses temporary files, validation, backups and atomic replacement to reduce the risk of destroying a valid index during recovery.

Deleted and modified source images are also reconciled with the local database and vector index.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for details.

## Security

The Python engine is intended to be accessible only through the loopback interface:

```text
127.0.0.1
```

It must not be exposed directly through:

```text
0.0.0.0
```

The desktop application generates a local token used to authenticate protected API requests.

The project is designed to operate without exposing the image collection through a LAN or WAN interface.

Additional security information is available in [`SECURITY.md`](SECURITY.md).

## Development

### Requirements

The development environment requires:

- Node.js
- pnpm
- Rust toolchain
- Python 3.12
- Tauri system dependencies for Linux

Python dependencies should be installed inside the project's virtual environment rather than globally.

### Install JavaScript dependencies

```bash
pnpm install
```

### Activate the Python environment

```bash
source .venv/bin/activate
```

### Validate the Python engine

```bash
cd engine

python -m ruff check src tests
python -m mypy src
python -m pytest
```

### Validate the frontend

From the project root:

```bash
pnpm typecheck
pnpm build
```

### Validate Rust

```bash
cd src-tauri

cargo check
cargo clippy --all-targets --all-features -- -D warnings
```

## Desktop development

Build the Python sidecar:

```bash
./scripts/build-sidecar.sh
```

Start the desktop application:

```bash
pnpm dev:desktop
```

## Production build

Build the sidecar first:

```bash
./scripts/build-sidecar.sh
```

Then create the Linux RPM package:

```bash
pnpm tauri build --bundles rpm
```

The resulting package is generated under:

```text
src-tauri/target/release/bundle/rpm/
```

## Version 0.1.0

The initial base release has validated:

| Component                    | Status |
| ---------------------------- | :----: |
| Local image indexing         | Passed |
| Semantic text search         | Passed |
| Image similarity search      | Passed |
| CLIP / ONNX inference        | Passed |
| FAISS vector search          | Passed |
| SQLite persistence           | Passed |
| Duplicate detection          | Passed |
| Modified-image handling      | Passed |
| Deleted-image reconciliation | Passed |
| FAISS recovery               | Passed |
| Safe indexing cancellation   | Passed |
| Tauri sidecar lifecycle      | Passed |
| Frontend production build    | Passed |
| Rust production build        | Passed |
| Fedora RPM packaging         | Passed |
| Fedora installation          | Passed |
| Clean application shutdown   | Passed |

The final Python engine test suite for the base release contains **50 passing tests**.

## Current scope

Local Vision Search searches only within image collections explicitly indexed by the user.

Version `0.1.0` does not provide global Internet reverse-image search and does not integrate with services such as Google Lens, Yandex Images or Bing Visual Search.

This limitation is intentional and preserves the local-first privacy model of the base application.

## Documentation

Technical documentation is maintained separately:

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — internal architecture, indexing, FAISS/SQLite consistency, concurrency and shutdown.
- [`SECURITY.md`](SECURITY.md) — security model, local API protection, data storage and vulnerability reporting.

## License

Copyright © 2026 Óscar Lara.

Source code is publicly visible for inspection, evaluation and educational purposes. Copying, modification, redistribution, commercial use and derivative works are restricted unless expressly permitted by the project's license.

See [`LICENSE`](LICENSE) for the complete terms.
