import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 30000,
  expect: { timeout: 7000 },
  use: {
    baseURL: process.env.STORE_ORIGIN,
    viewport: { width: 1440, height: 960 },
  },
});
