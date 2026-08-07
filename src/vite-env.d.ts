/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_APP_NAME: string;
  readonly VITE_MAX_SEARCH_RESULTS: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
