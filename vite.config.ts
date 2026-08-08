import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const host = process.env.TAURI_DEV_HOST;

export default defineConfig({
  plugins: [react()],

  clearScreen: false,

  server: {
    port: 1420,
    strictPort: true,

    host: host ?? "127.0.0.1",

    hmr:
      host !== undefined
        ? {
            protocol: "ws",
            host,
            port: 1421,
          }
        : true,

    watch: {
      ignored: ["**/src-tauri/**", "**/engine/**"],
    },
  },

  build: {
    target: "es2022",
    sourcemap: false,
    minify: "esbuild",
    reportCompressedSize: true,
    chunkSizeWarningLimit: 750,
  },
});
