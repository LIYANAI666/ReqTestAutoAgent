import { expect, request, test } from '@playwright/test'

const API_BASE = 'http://127.0.0.1:8010'
const E2E_USERNAME = 'e2e_user'
const E2E_PASSWORD = 'E2ePass123'

/** 只读冒烟：页面可渲染、未跳登录、无前端运行时错误 */
const PAGES = [
  { path: '/dashboard', title: '首页' },
  { path: '/testcases', title: '测试用例' },
  { path: '/test-runs', title: '测试执行' },
  { path: '/models', title: 'AI 模型管理' }
]

test.beforeEach(async ({ page }) => {
  // 登录接口本身无图形验证码，直接取 token 注入 localStorage，避免测试依赖验证码识别
  const api = await request.newContext()
  const login = await api.post(`${API_BASE}/api/v1/auth/login`, {
    data: { username: E2E_USERNAME, password: E2E_PASSWORD }
  })
  const bodyText = await login.text()
  expect(login.ok(), `登录失败: ${bodyText}`).toBeTruthy()

  const payload = JSON.parse(bodyText)
  const { token, user } = payload.data
  expect(token, '登录响应缺少 token').toBeTruthy()
  await api.dispose()

  await page.addInitScript(
    ({ tokenValue, userValue }) => {
      localStorage.setItem('token', tokenValue)
      localStorage.setItem('user', JSON.stringify(userValue))
    },
    { tokenValue: token, userValue: user }
  )
})

for (const item of PAGES) {
  test(`smoke ${item.path}`, async ({ page }) => {
    const errors: string[] = []
    page.on('pageerror', (err) => errors.push(err.message))
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text())
    })

    await page.goto(item.path)

    await expect(page).toHaveURL(new RegExp(`${item.path}$`))
    await expect(page.locator('.rt-page')).toBeVisible()
    await expect(page.getByText(item.title).first()).toBeVisible()

    expect(errors, `页面存在运行时错误:\n${errors.join('\n')}`).toEqual([])
  })
}
