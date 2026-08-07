export function App() {
  return (
    <main className="app-shell">
      <section className="phase-card">
        <span className="phase-label">Local Vision Search</span>

        <h1>Búsqueda visual privada y local</h1>

        <p>
          La aplicación está preparada para ejecutar la indexación, los
          embeddings y las búsquedas exclusivamente en este dispositivo.
        </p>

        <dl className="architecture-status">
          <div>
            <dt>Desktop</dt>
            <dd>Tauri 2</dd>
          </div>

          <div>
            <dt>Interfaz</dt>
            <dd>React + TypeScript</dd>
          </div>

          <div>
            <dt>Motor</dt>
            <dd>Python + ONNX Runtime</dd>
          </div>

          <div>
            <dt>Índice</dt>
            <dd>FAISS + SQLite</dd>
          </div>
        </dl>
      </section>
    </main>
  );
}
