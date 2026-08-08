import { IndexingPanel } from "./components/indexing/IndexingPanel";

import { SearchPanel } from "./components/search/SearchPanel";

import { useEngine } from "./hooks/use-engine";

export function App() {
  const { health, folders, loading, error, refresh } = useEngine();

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Local Vision Search</p>

          <h1>Búsqueda visual privada</h1>
        </div>

        <button
          className={"secondary-button"}
          type="button"
          onClick={() => {
            void refresh();
          }}
          disabled={loading}
        >
          Actualizar
        </button>
      </header>

      <section className="status-grid" aria-label={"Estado del engine"}>
        <article className={"status-card"}>
          <span>Engine</span>

          <strong>
            {loading ? "Comprobando" : (health?.status ?? "Desconectado")}
          </strong>
        </article>

        <article className={"status-card"}>
          <span>Modelo</span>

          <strong>
            {health?.modelLoaded ? "CLIP listo" : "No disponible"}
          </strong>
        </article>

        <article className={"status-card"}>
          <span>Vectores</span>

          <strong>{health?.vectorCount ?? 0}</strong>
        </article>

        <article className={"status-card"}>
          <span>Carpetas</span>

          <strong>{folders.length}</strong>
        </article>
      </section>

      {error !== null && (
        <section className={"error-panel"} role="alert">
          <strong>Engine no disponible</strong>

          <p>{error}</p>
        </section>
      )}

      <section className={"workspace"}>
        <div className={"workspace-main"}>
          <SearchPanel />

          <IndexingPanel />

          <article className={"workspace-panel"}>
            <div className={"section-heading"}>
              <div>
                <p className={"eyebrow"}>Biblioteca</p>

                <h2>Carpetas indexadas</h2>
              </div>

              <span className={"status-pill"}>{folders.length}</span>
            </div>

            {folders.length === 0 ? (
              <p className={"muted"}>Todavía no hay carpetas registradas.</p>
            ) : (
              <ul className={"folder-list"}>
                {folders.map((folder) => (
                  <li key={folder.id}>
                    <div className={"folder-info"}>
                      <strong>{folder.absolutePath}</strong>

                      <span>
                        {folder.recursive
                          ? "Incluye " + "subcarpetas"
                          : "Solo " + "carpeta"}
                      </span>
                    </div>

                    <div className={"folder-count"}>
                      <strong>{folder.imageCount}</strong>

                      <span>imágenes</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </article>
        </div>

        <aside className={"workspace-sidebar"}>
          <article className={"workspace-panel " + "sticky-panel"}>
            <p className={"eyebrow"}>Motor local</p>

            <h2>Estado</h2>

            <dl className={"engine-details"}>
              <div>
                <dt>Versión</dt>

                <dd>{health?.version ?? "—"}</dd>
              </div>

              <div>
                <dt>Base de datos</dt>

                <dd>
                  {health?.databaseReady ? "Lista" : "No " + "disponible"}
                </dd>
              </div>

              <div>
                <dt>Modelo</dt>

                <dd>{health?.modelLoaded ? "CLIP" : "—"}</dd>
              </div>

              <div>
                <dt>Índice</dt>

                <dd>{health?.vectorCount ?? 0} vectores</dd>
              </div>
            </dl>

            <p className={"privacy-note"}>
              Las imágenes se procesan localmente. La interfaz no envía archivos
              a servicios externos.
            </p>
          </article>
        </aside>
      </section>
    </main>
  );
}
