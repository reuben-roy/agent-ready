import { defineConfig } from "@playwright/test";
const remote = process.env.SITE_URL;
export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  use: {
    baseURL: remote ?? "http://127.0.0.1:4392",
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
  },
  webServer: remote
    ? undefined
    : {
        command:
          "python3 -m http.server 4392 --bind 127.0.0.1 --directory dist",
        port: 4392,
        stderr: "ignore",
      },
});
