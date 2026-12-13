export default ({ mode }: { mode?: string }) => ({
  worker: {
    name: mode === "production" ? "agent-ready-site" : "agent-ready-preview",
    compatibilityDate: "2026-11-01",
    workersDev: mode !== "production",
    domains: mode === "production" ? ["agent-ready.explosion.fun"] : [],
    assets: { notFoundHandling: "404-page" },
  },
});
