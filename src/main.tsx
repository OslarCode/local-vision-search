import { StrictMode } from "react";

import { createRoot } from "react-dom/client";

import { App } from "./App";

import { AppStateProvider } from "./state/app-state";

import "./styles.css";

const rootElement = document.getElementById("root");

if (rootElement === null) {
  throw new Error('No se encontró el elemento raíz "#root".');
}

createRoot(rootElement).render(
  <StrictMode>
    <AppStateProvider>
      <App />
    </AppStateProvider>
  </StrictMode>,
);
