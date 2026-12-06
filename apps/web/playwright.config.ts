import { defineConfig, devices } from "@playwright/test";

// Run against already-running servers: API on API_URL, web on BASE_URL.
//   uv run --directory apps/api uvicorn somewhere_api.main:app --port 8000
//   npm --prefix apps/web run dev
export default defineConfig({
  testDir: "tests/e2e",
  timeout: 45_000,
  retries: 0,
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
