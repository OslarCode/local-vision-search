import { useCallback, useEffect, useState } from "react";

import { getCurrentWebview } from "@tauri-apps/api/webview";

import { open } from "@tauri-apps/plugin-dialog";

import {
  getQueryImagePreview,
  search as searchImages,
  type QueryImagePreview,
} from "../../api/engine";

import type {
  CropRegion,
  SearchFilters,
  SearchMode,
  SearchQuery,
  SearchResult,
} from "../../contracts/types";

import { useEngine } from "../../hooks/use-engine";

import { CropSelector } from "../crop/CropSelector";

import {
  DEFAULT_FILTERS,
  SearchFiltersPanel,
  type SearchFilterValues,
} from "../filters/SearchFiltersPanel";

import { SearchResults } from "../gallery/SearchResults";

import "./search.css";

const SUPPORTED_EXTENSIONS = new Set([
  "jpg",
  "jpeg",
  "png",
  "webp",
  "gif",
  "bmp",
]);

const DIALOG_EXTENSIONS = [
  "jpg",
  "jpeg",
  "png",
  "webp",
  "gif",
  "bmp",
  "JPG",
  "JPEG",
  "PNG",
  "WEBP",
  "GIF",
  "BMP",
];

function isSupportedImage(path: string): boolean {
  const extension = path.split(".").pop()?.toLowerCase();

  return extension !== undefined && SUPPORTED_EXTENSIONS.has(extension);
}

function positiveInteger(value: string): number | null {
  if (value.trim().length === 0) {
    return null;
  }

  const parsed = Number.parseInt(value, 10);

  if (!Number.isFinite(parsed) || parsed <= 0) {
    return null;
  }

  return parsed;
}

function buildFilters(values: SearchFilterValues): SearchFilters | undefined {
  const minWidth = positiveInteger(values.minWidth);

  const maxWidth = positiveInteger(values.maxWidth);

  const minHeight = positiveInteger(values.minHeight);

  const maxHeight = positiveInteger(values.maxHeight);

  const hasFilters =
    values.minSimilarity > 0 ||
    values.folderIds.length > 0 ||
    minWidth !== null ||
    maxWidth !== null ||
    minHeight !== null ||
    maxHeight !== null ||
    values.modifiedAfter.length > 0 ||
    values.modifiedBefore.length > 0;

  if (!hasFilters) {
    return undefined;
  }

  return {
    ...(values.minSimilarity > 0
      ? {
          minSimilarity: values.minSimilarity / 100,
        }
      : {}),

    ...(values.folderIds.length > 0
      ? {
          folderIds: [...values.folderIds],
        }
      : {}),

    ...(minWidth !== null
      ? {
          minWidth,
        }
      : {}),

    ...(maxWidth !== null
      ? {
          maxWidth,
        }
      : {}),

    ...(minHeight !== null
      ? {
          minHeight,
        }
      : {}),

    ...(maxHeight !== null
      ? {
          maxHeight,
        }
      : {}),

    ...(values.modifiedAfter.length > 0
      ? {
          modifiedAfter: new Date(
            `${values.modifiedAfter}T00:00:00`,
          ).toISOString(),
        }
      : {}),

    ...(values.modifiedBefore.length > 0
      ? {
          modifiedBefore: new Date(
            `${values.modifiedBefore}T23:59:59.999`,
          ).toISOString(),
        }
      : {}),
  };
}

export function SearchPanel() {
  const { folders } = useEngine();

  const [mode, setMode] = useState<SearchMode>("text");

  const [text, setText] = useState("");

  const [imagePath, setImagePath] = useState<string | null>(null);

  const [imagePreview, setImagePreview] = useState<QueryImagePreview | null>(
    null,
  );

  const [crop, setCrop] = useState<CropRegion | null>(null);

  const [filters, setFilters] = useState<SearchFilterValues>(DEFAULT_FILTERS);

  const [results, setResults] = useState<readonly SearchResult[]>([]);

  const [totalCandidates, setTotalCandidates] = useState(0);

  const [executionTimeMs, setExecutionTimeMs] = useState<number | null>(null);

  const [searching, setSearching] = useState(false);

  const [loadingPreview, setLoadingPreview] = useState(false);

  const [error, setError] = useState<string | null>(null);

  const [dragActive, setDragActive] = useState(false);

  const loadImage = useCallback(async (path: string): Promise<void> => {
    if (!isSupportedImage(path)) {
      setError("El archivo no tiene un formato de imagen compatible.");

      return;
    }

    setError(null);
    setMode("image");
    setImagePath(path);
    setImagePreview(null);
    setCrop(null);
    setLoadingPreview(true);

    try {
      const preview = await getQueryImagePreview(path);

      setImagePreview(preview);
    } catch (caught: unknown) {
      const message =
        caught instanceof Error
          ? caught.message
          : "No se pudo cargar " + "la imagen.";

      setError(message);
      setImagePath(null);
    } finally {
      setLoadingPreview(false);
    }
  }, []);

  const selectImage = useCallback(async (): Promise<void> => {
    try {
      const selected = await open({
        directory: false,
        multiple: false,
        title: "Seleccionar imagen de búsqueda",
        filters: [
          {
            name: "Imágenes compatibles",
            extensions: DIALOG_EXTENSIONS,
          },
        ],
      });

      if (selected !== null) {
        await loadImage(selected);
      }
    } catch (caught: unknown) {
      const message =
        caught instanceof Error
          ? caught.message
          : "No se pudo abrir " + "el selector.";

      setError(message);
    }
  }, [loadImage]);

  useEffect(() => {
    let disposed = false;

    let unlisten: (() => void) | undefined;

    void getCurrentWebview()
      .onDragDropEvent((event) => {
        if (event.payload.type === "over") {
          setDragActive(true);

          return;
        }

        if (event.payload.type === "drop") {
          setDragActive(false);

          const image = event.payload.paths.find(isSupportedImage);

          if (image === undefined) {
            setError("No se ha soltado ninguna imagen compatible.");

            return;
          }

          void loadImage(image);

          return;
        }

        setDragActive(false);
      })
      .then((unsubscribe) => {
        if (disposed) {
          unsubscribe();

          return;
        }

        unlisten = unsubscribe;
      })
      .catch((caught: unknown) => {
        const message =
          caught instanceof Error
            ? caught.message
            : "No se pudo " + "activar el " + "drag & drop.";

        setError(message);
      });

    return () => {
      disposed = true;

      if (unlisten !== undefined) {
        unlisten();
      }
    };
  }, [loadImage]);

  const executeSearch = useCallback(async (): Promise<void> => {
    setError(null);

    const searchFilters = buildFilters(filters);

    let query: SearchQuery;

    if (mode === "text") {
      const normalized = text.trim();

      if (normalized.length === 0) {
        setError("Escribe una descripción para realizar la búsqueda.");

        return;
      }

      query = {
        mode: "text",
        text: normalized,
        limit: 25,
        sortBy: "similarity",
        sortDirection: "desc",

        ...(searchFilters !== undefined
          ? {
              filters: searchFilters,
            }
          : {}),
      };
    } else {
      if (imagePath === null) {
        setError("Selecciona o arrastra una imagen para buscar.");

        return;
      }

      query = {
        mode: "image",
        imagePath,
        limit: 25,
        sortBy: "similarity",
        sortDirection: "desc",

        ...(crop !== null
          ? {
              crop,
            }
          : {}),

        ...(searchFilters !== undefined
          ? {
              filters: searchFilters,
            }
          : {}),
      };
    }

    setSearching(true);

    try {
      const response = await searchImages(query);

      setResults(response.results);

      setTotalCandidates(response.totalCandidates);

      setExecutionTimeMs(response.executionTimeMs);
    } catch (caught: unknown) {
      const message =
        caught instanceof Error
          ? caught.message
          : "La búsqueda " + "ha fallado.";

      setError(message);
      setResults([]);
      setTotalCandidates(0);
      setExecutionTimeMs(null);
    } finally {
      setSearching(false);
    }
  }, [crop, filters, imagePath, mode, text]);

  return (
    <section className="search-panel" aria-labelledby={"search-title"}>
      <div className={"section-heading"}>
        <div>
          <p className="eyebrow">Buscar</p>

          <h2 id="search-title">Búsqueda inversa</h2>
        </div>

        <span
          className={
            searching ? "status-pill " + "status-pill-running" : "status-pill"
          }
        >
          {searching ? "Buscando" : "Local"}
        </span>
      </div>

      <div
        className={"search-mode-tabs"}
        role="tablist"
        aria-label={"Tipo de búsqueda"}
      >
        <button
          type="button"
          role="tab"
          aria-selected={mode === "text"}
          className={
            mode === "text" ? "search-mode-tab " + "active" : "search-mode-tab"
          }
          onClick={() => {
            setMode("text");
          }}
        >
          Por texto
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={mode === "image"}
          className={
            mode === "image" ? "search-mode-tab " + "active" : "search-mode-tab"
          }
          onClick={() => {
            setMode("image");
          }}
        >
          Por imagen
        </button>
      </div>

      {mode === "text" ? (
        <div className={"text-search"}>
          <label htmlFor={"text-search-input"}>
            Describe lo que quieres encontrar
          </label>

          <div className={"search-input-row"}>
            <input
              id={"text-search-input"}
              type="text"
              value={text}
              placeholder={"Ej. a red car, a person, a mountain..."}
              autoComplete="off"
              disabled={searching}
              onChange={(event) => {
                setText(event.currentTarget.value);
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  void executeSearch();
                }
              }}
            />

            <button
              type="button"
              className={"primary-button"}
              disabled={searching || text.trim().length === 0}
              onClick={() => {
                void executeSearch();
              }}
            >
              Buscar
            </button>
          </div>
        </div>
      ) : (
        <>
          <div
            className={
              dragActive
                ? "image-drop-zone " + "drag-active"
                : "image-drop-zone"
            }
          >
            <div className={"image-drop-content"}>
              <strong>
                {imagePath === null
                  ? "Arrastra una " + "imagen aquí"
                  : "Imagen " + "seleccionada"}
              </strong>

              <p title={imagePath ?? undefined}>
                {imagePath ?? "JPG, PNG, " + "WebP, GIF " + "o BMP"}
              </p>

              <div className={"image-search-actions"}>
                <button
                  type="button"
                  className={"secondary-button"}
                  disabled={searching || loadingPreview}
                  onClick={() => {
                    void selectImage();
                  }}
                >
                  Seleccionar imagen
                </button>

                <button
                  type="button"
                  className={"primary-button"}
                  disabled={searching || loadingPreview || imagePath === null}
                  onClick={() => {
                    void executeSearch();
                  }}
                >
                  Buscar similares
                </button>
              </div>
            </div>
          </div>

          {loadingPreview && (
            <p className="muted">Preparando previsualización...</p>
          )}

          {imagePreview !== null && (
            <CropSelector
              source={imagePreview.dataUrl}
              dimensions={imagePreview.dimensions}
              value={crop}
              disabled={searching}
              onChange={setCrop}
            />
          )}
        </>
      )}

      <SearchFiltersPanel
        folders={folders}
        value={filters}
        disabled={searching}
        onChange={setFilters}
      />

      {error !== null && (
        <div className={"inline-error"} role="alert">
          {error}
        </div>
      )}

      <div className={"search-results-header"}>
        <div>
          <strong>Resultados</strong>

          <span>
            {results.length}
            {" de "}
            {totalCandidates}
          </span>
        </div>

        {executionTimeMs !== null && (
          <span>{executionTimeMs.toFixed(1)} ms</span>
        )}
      </div>

      <SearchResults results={results} />
    </section>
  );
}
