import { useCallback, useState } from "react";

import { open } from "@tauri-apps/plugin-dialog";

import { useEngine } from "../../hooks/use-engine";

import { useIndexing } from "../../hooks/use-indexing";

function formatProgress(value: number): string {
  const percentage = Math.round(Math.max(0, Math.min(1, value)) * 100);

  return `${percentage}%`;
}

export function IndexingPanel() {
  const { refresh } = useEngine();

  const [selectedFolder, setSelectedFolder] = useState<string | null>(null);

  const [recursive, setRecursive] = useState(true);

  const [forceReindex, setForceReindex] = useState(false);

  const refreshAfterJob = useCallback(async (): Promise<void> => {
    await refresh();
  }, [refresh]);

  const { job, running, error, start, cancel, reset } =
    useIndexing(refreshAfterJob);

  const chooseFolder = useCallback(async (): Promise<void> => {
    const selected = await open({
      directory: true,
      multiple: false,
      recursive: true,
      title: "Seleccionar carpeta de imágenes",
    });

    if (selected === null) {
      return;
    }

    setSelectedFolder(selected);

    reset();
  }, [reset]);

  const startIndexing = useCallback(async (): Promise<void> => {
    if (selectedFolder === null) {
      return;
    }

    await start({
      folderPath: selectedFolder,

      recursive,

      followSymlinks: false,

      forceReindex,
    });
  }, [forceReindex, recursive, selectedFolder, start]);

  const progress = job?.progress ?? null;

  const summary = job?.summary ?? null;

  return (
    <section className="indexing-panel" aria-labelledby={"indexing-title"}>
      <div className={"section-heading"}>
        <div>
          <p className="eyebrow">Biblioteca</p>

          <h2 id="indexing-title">Añadir carpeta</h2>
        </div>

        <span
          className={
            running ? "status-pill " + "status-pill-running" : "status-pill"
          }
        >
          {running ? "Indexando" : "Preparado"}
        </span>
      </div>

      <p className={"section-description"}>
        Selecciona una carpeta local. Sus imágenes se procesarán exclusivamente
        en este equipo.
      </p>

      <div className={"folder-selector"}>
        <button
          className={"primary-button"}
          type="button"
          onClick={() => {
            void chooseFolder();
          }}
          disabled={running}
        >
          Seleccionar carpeta
        </button>

        <div className={"selected-path"} title={selectedFolder ?? undefined}>
          {selectedFolder ?? "Ninguna carpeta " + "seleccionada"}
        </div>
      </div>

      <div className={"indexing-options"}>
        <label className={"checkbox-option"}>
          <input
            type="checkbox"
            checked={recursive}
            disabled={running}
            onChange={(event) => {
              setRecursive(event.currentTarget.checked);
            }}
          />

          <span>Incluir subcarpetas</span>
        </label>

        <label className={"checkbox-option"}>
          <input
            type="checkbox"
            checked={forceReindex}
            disabled={running}
            onChange={(event) => {
              setForceReindex(event.currentTarget.checked);
            }}
          />

          <span>Forzar reindexación</span>
        </label>
      </div>

      <div className={"indexing-actions"}>
        <button
          className={"primary-button"}
          type="button"
          disabled={selectedFolder === null || running}
          onClick={() => {
            void startIndexing();
          }}
        >
          Iniciar indexación
        </button>

        {running && (
          <button
            className={"danger-button"}
            type="button"
            onClick={() => {
              void cancel();
            }}
          >
            Cancelar
          </button>
        )}
      </div>

      {error !== null && (
        <div className={"inline-error"} role="alert">
          {error}
        </div>
      )}

      {job !== null && (
        <div className={"indexing-progress"}>
          <div className={"progress-heading"}>
            <strong>
              {job.state === "completed"
                ? "Indexación " + "completada"
                : job.state === "cancelled"
                  ? "Cancelada"
                  : job.state === "failed"
                    ? "Error"
                    : "Procesando " + "imágenes"}
            </strong>

            <span>
              {progress !== null ? formatProgress(progress.progress) : "0%"}
            </span>
          </div>

          <progress
            className={"progress-bar"}
            max={1}
            value={progress?.progress ?? 0}
          />

          {progress !== null && (
            <dl className={"progress-stats"}>
              <div>
                <dt>Descubiertas</dt>

                <dd>{progress.discoveredFiles}</dd>
              </div>

              <div>
                <dt>Procesadas</dt>

                <dd>{progress.processedFiles}</dd>
              </div>

              <div>
                <dt>Nuevas</dt>

                <dd>{progress.indexedImages}</dd>
              </div>

              <div>
                <dt>Duplicadas</dt>

                <dd>{progress.duplicateImages}</dd>
              </div>

              <div>
                <dt>Omitidas</dt>

                <dd>{progress.skippedImages}</dd>
              </div>

              <div>
                <dt>Fallidas</dt>

                <dd>{progress.failedImages}</dd>
              </div>
            </dl>
          )}

          {progress?.currentPath !== null &&
            progress?.currentPath !== undefined && (
              <p className={"current-file"} title={progress.currentPath}>
                {progress.currentPath}
              </p>
            )}

          {summary !== null && (
            <p className={"indexing-summary"}>
              {summary.indexedImages} nuevas, {summary.updatedImages}{" "}
              actualizadas, {summary.duplicateImages} duplicadas y{" "}
              {summary.failedImages} fallidas.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
