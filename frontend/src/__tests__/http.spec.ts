import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('element-plus', () => ({ ElMessage: { error: vi.fn() } }))

import { ElMessage } from 'element-plus'
import http from '@/utils/http'

/** 用自定义 adapter 模拟响应，避免发出真实请求 */
function mockResponse(status: number, data: unknown) {
  let lastConfig: any
  http.defaults.adapter = async (config: any) => {
    lastConfig = config
    const response = {
      data,
      status,
      statusText: status === 401 ? 'Unauthorized' : 'OK',
      headers: {},
      config
    }
    if (status >= 200 && status < 300) {
      return response
    }
    return Promise.reject(
      Object.assign(new Error(`Request failed with status code ${status}`), { response })
    )
  }
  return () => lastConfig
}

describe('http 拦截器', () => {
  beforeEach(() => {
    localStorage.clear()
    Object.defineProperty(window, 'location', { value: { href: '' }, writable: true })
    vi.mocked(ElMessage.error).mockClear()
  })

  it('localStorage 有 token 时请求头自动携带 Bearer 认证信息', async () => {
    localStorage.setItem('token', 'abc123')
    const getLastConfig = mockResponse(200, { ok: true })

    await http.get('/ping')

    expect(getLastConfig().headers.Authorization).toBe('Bearer abc123')
  })

  it('localStorage 无 token 时不携带 Authorization', async () => {
    const getLastConfig = mockResponse(200, { ok: true })

    await http.get('/ping')

    expect(getLastConfig().headers.Authorization).toBeUndefined()
  })

  it('响应成功时直接返回 response.data', async () => {
    mockResponse(200, { success: true, data: { id: 1 } })

    const result = (await http.get('/projects')) as any

    expect(result).toEqual({ success: true, data: { id: 1 } })
  })

  it('业务接口返回 401 时清空登录态与用例缓存并跳转登录页', async () => {
    localStorage.setItem('token', 'expired-token')
    localStorage.setItem('user', JSON.stringify({ user_id: 'u1' }))
    localStorage.setItem('testcase_cache_u1', '{}')
    localStorage.setItem('testcase_projects_u1', '[]')
    localStorage.setItem('testcase_current_project_u1', '"p1"')
    localStorage.setItem('testcase_selection_u1', '[]')
    localStorage.setItem('rt_locale', 'zh-CN')
    mockResponse(401, {})

    await expect(http.get('/projects')).rejects.toBeTruthy()

    expect(localStorage.getItem('token')).toBeNull()
    expect(localStorage.getItem('user')).toBeNull()
    expect(localStorage.getItem('testcase_cache_u1')).toBeNull()
    expect(localStorage.getItem('testcase_projects_u1')).toBeNull()
    expect(localStorage.getItem('testcase_current_project_u1')).toBeNull()
    expect(localStorage.getItem('testcase_selection_u1')).toBeNull()
    expect(localStorage.getItem('rt_locale')).toBe('zh-CN')
    expect(window.location.href).toBe('/login')
    expect(ElMessage.error).toHaveBeenCalledWith('登录已过期，请重新登录')
  })

  it('/auth/login 返回 401 时不跳转也不清除 token', async () => {
    localStorage.setItem('token', 'still-valid')
    mockResponse(401, {})

    await expect(http.post('/auth/login', { username: 'a' })).rejects.toBeTruthy()

    expect(localStorage.getItem('token')).toBe('still-valid')
    expect(window.location.href).toBe('')
    expect(ElMessage.error).not.toHaveBeenCalled()
  })
})
