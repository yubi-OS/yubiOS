import { bindings, defineConfig } from "cf/config";

// A staging build is closed until the Access and D1 bindings are configured.
// Opt into the isolated Phase 0 entry point only for loopback development.
const local = process.env.SCP_LOCAL_PREVIEW === "1";
export default defineConfig({
  worker: {
    name: local ? "scp-local-preview" : "steady-control-plane",
    entrypoint: local ? "./worker.mjs" : "./staging.mjs",
    compatibilityDate: "2026-12-31",
    workersDev: false,
    previewUrls: false,
    env: local ? {} : {
      DB: bindings.d1({ name: "steady-control-plane-staging" }),
      LIMIT: bindings.rateLimit({ namespace: "367101", simple: { limit: 60, period: 60 } }),
      TEAM: bindings.text(process.env.SCP_TEAM || ""),
      AUD: bindings.text(process.env.SCP_AUD || ""),
      OPERATOR_HASH: bindings.text(process.env.SCP_OPERATOR_HASH || ""),
    },
  },
});
