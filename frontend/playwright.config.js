import { defineConfig } from '@playwright/test'

// End-to-end: real FastAPI backend (fresh SQLite + demo seed) + Vite dev server.
// Run: npx playwright install chromium && npm run test:e2e
const py = process.env.PYTHON || 'python'
const db = `sqlite:///${process.env.E2E_DB || '/tmp/campusconnect-e2e.db'}`

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  workers: 1,                       // tests share one seeded database
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  webServer: [
    {
      command: `rm -f ${db.replace('sqlite:///', '')} && ${py} -m scripts.seed && ${py} -m uvicorn app.main:app --port 8000`,
      cwd: '../backend',
      url: 'http://localhost:8000/api/health',
      env: { DATABASE_URL: db, AI_MODE: 'tfidf-hash', RATE_LIMIT_ENABLED: 'false', ADMIN_EMAILS: 'sneha@demo.edu' },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    { command: 'npm run dev -- --port 5173 --strictPort', url: 'http://localhost:5173', reuseExistingServer: false },
  ],
})
