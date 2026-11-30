import path from 'path'
import { fileURLToPath } from 'url'
import { defineConfig, devices } from '@playwright/test'

// 项目为 ESM（package.json type=module），需显式还原 __dirname
const __dirname = path.dirname(fileURLToPath(import.meta.url))

const BACKEND_PORT = 8010
const FRONTEND_PORT = 4173
const repoRoot = path.resolve(__dirname, '..')

const pythonExec =
  process.platform === 'win32'
    ? '.\\\\.venv310\\\\Scripts\\\\python.exe'
    : 'python'

const backendEnv = {
  DATABASE_URL: 'sqlite:///./e2e.db',
  ENVIRONMENT: 'development',
  PYTHONUTF8: '1'
}

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['dot'], ['html', { open: 'never' }]] : [['list']],
  use: {
    baseURL: `http://127.0.0.1:${FRONTEND_PORT}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure'
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] }
    }
  ],
  webServer: [
    {
      command: `${pythonExec} scripts/seed_e2e_user.py && ${pythonExec} -m uvicorn api.main:app --host 127.0.0.1 --port ${BACKEND_PORT}`,
      cwd: repoRoot,
      url: `http://127.0.0.1:${BACKEND_PORT}/health`,
      timeout: 180_000,
      reuseExistingServer: !process.env.CI,
      env: backendEnv
    },
    {
      command: `npm run preview -- --host 127.0.0.1 --port ${FRONTEND_PORT} --strictPort`,
      cwd: __dirname,
      url: `http://127.0.0.1:${FRONTEND_PORT}`,
      timeout: 120_000,
      reuseExistingServer: !process.env.CI,
      env: { VITE_PROXY_TARGET: `http://127.0.0.1:${BACKEND_PORT}` }
    }
  ]
})
