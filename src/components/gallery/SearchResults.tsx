import { useEffect, useState } from "react";

import { getImagePreview } from "../../api/engine";

import type { SearchResult } from "../../contracts/types";

interface SearchResultsProps {
  readonly results: readonly SearchResult[];
}

interface ResultPreviewProps {
  readonly result: SearchResult;
}

function formatPercentage(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  const kilobytes = bytes / 1024;

  if (kilobytes < 1024) {
    return `${kilobytes.toFixed(1)} KB`;
  }

  const megabytes = kilobytes / 1024;

  return `${megabytes.toFixed(1)} MB`;
}

function ResultPreview({ result }: ResultPreviewProps) {
  const [source, setSource] = useState<string | null>(null);

  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;

    setSource(null);
    setFailed(false);

    void getImagePreview(result.image.id)
      .then((nextSource) => {
        if (active) {
          setSource(nextSource);
        }
      })
      .catch(() => {
        if (active) {
          setFailed(true);
        }
      });

    return () => {
      active = false;
    };
  }, [result.image.id]);

  if (failed) {
    return (
      <div className={"result-preview " + "result-preview-unavailable"}>
        Vista no disponible
      </div>
    );
  }

  if (source === null) {
    return (
      <div className={"result-preview " + "result-preview-loading"}>
        Cargando
      </div>
    );
  }

  return (
    <div className={"result-preview"}>
      <img src={source} alt="" loading="lazy" draggable={false} />
    </div>
  );
}

export function SearchResults({ results }: SearchResultsProps) {
  if (results.length === 0) {
    return (
      <div className={"search-empty-state"}>
        <strong>Sin resultados</strong>

        <p>
          Ejecuta una búsqueda para comparar la consulta con las imágenes
          indexadas.
        </p>
      </div>
    );
  }

  return (
    <div className={"results-grid"}>
      {results.map((result) => (
        <article className={"result-card"} key={result.image.id}>
          <ResultPreview result={result} />

          <div className={"result-card-header"}>
            <span className={"result-rank"}>#{result.rank}</span>

            <strong className={"result-score"}>
              {formatPercentage(result.similarity)}
            </strong>
          </div>

          <div
            className={"similarity-meter"}
            aria-label={`Similitud ${formatPercentage(result.similarity)}`}
          >
            <div
              className={"similarity-meter-value"}
              style={{
                width: formatPercentage(result.similarity),
              }}
            />
          </div>

          <div className={"result-content"}>
            <strong
              className={"result-file-name"}
              title={result.image.fileName}
            >
              {result.image.fileName}
            </strong>

            <p className={"result-path"} title={result.image.absolutePath}>
              {result.image.absolutePath}
            </p>

            <dl className={"result-metadata"}>
              <div>
                <dt>Resolución</dt>

                <dd>
                  {result.image.dimensions.width}×
                  {result.image.dimensions.height}
                </dd>
              </div>

              <div>
                <dt>Tamaño</dt>

                <dd>{formatFileSize(result.image.fileSizeBytes)}</dd>
              </div>

              <div>
                <dt>Coseno</dt>

                <dd>{result.explanation.cosineSimilarity.toFixed(4)}</dd>
              </div>

              <div>
                <dt>Crop</dt>

                <dd>{result.explanation.cropApplied ? "Sí" : "No"}</dd>
              </div>
            </dl>
          </div>
        </article>
      ))}
    </div>
  );
}
