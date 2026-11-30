import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/auth', () => ({
  authApi: {
    loginByUsername: vi.fn(),
    loginByPhone: vi.fn(),
    loginByEmail: vi.fn(),
    getCurrentUser: vi.fn()
  }
}))

vi.mock('@/api/project', () => ({
  projectApi: { getList: vi.fn(), create: vi.fn() }
}))

// 保留真实的缓存清理实现，同时包装为可断言调用的 mock
vi.mock('@/stores/testcaseCache', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/stores/testcaseCache')>()
  return { ...actual, clearAllUserCaches: vi.fn(actual.clearAllUserCaches) }
})

import { useUserStore } from '@/stores/user'
import { clearAllUserCaches } from '@/stores/testcaseCache'

describe('user store 登出与缓存清理', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.mocked(clearAllUserCaches).mockClear()
  })

  it('登出后清除 token、user 及所有用例缓存', () => {
    localStorage.setItem('token', 'token-1')
    localStorage.setItem('user', JSON.stringify({ user_id: 'u1', username: 'tester' }))
    localStorage.setItem('testcase_cache_u1', '{}')
    localStorage.setItem('testcase_projects_u1', '[]')
    localStorage.setItem('testcase_current_project_u1', '"p1"')
    localStorage.setItem('testcase_selection_u1', '[]')
    localStorage.setItem('rt_locale', 'zh-CN')

    const store = useUserStore()
    store.initFromStorage()
    expect(store.token).toBe('token-1')
    expect(store.user?.username).toBe('tester')
    expect(store.isLoggedIn).toBe(true)

    store.logout()

    expect(store.token).toBe('')
    expect(store.user).toBeNull()
    expect(store.isLoggedIn).toBe(false)
    expect(localStorage.getItem('token')).toBeNull()
    expect(localStorage.getItem('user')).toBeNull()
    expect(localStorage.getItem('testcase_cache_u1')).toBeNull()
    expect(localStorage.getItem('testcase_projects_u1')).toBeNull()
    expect(localStorage.getItem('testcase_current_project_u1')).toBeNull()
    expect(localStorage.getItem('testcase_selection_u1')).toBeNull()
    expect(clearAllUserCaches).toHaveBeenCalledTimes(1)
  })

  it('登出只清理用户与用例缓存，不影响其它本地数据', () => {
    localStorage.setItem('token', 'token-2')
    localStorage.setItem('user', JSON.stringify({ user_id: 'u2', username: 'other' }))
    localStorage.setItem('rt_locale', 'en-US')

    const store = useUserStore()
    store.logout()

    expect(localStorage.getItem('rt_locale')).toBe('en-US')
    expect(localStorage.getItem('token')).toBeNull()
    expect(clearAllUserCaches).toHaveBeenCalledTimes(1)
  })
})
