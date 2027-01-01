import { defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "steady-control-plane",
    entrypoint: "./worker.mjs",
    compatibilityDate: "2026-12-31",
    workersDev: false,
    previewUrls: false,
  },
});
