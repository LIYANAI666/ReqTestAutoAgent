import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'
import { clearAllUserCaches } from '@/stores/testcaseCache'

export interface UserInfo {
  id: number
  user_id: string
  username: string
  nickname: string
  real_name: string
  role: string
  department: string
  email: string
  phone: string
  bio?: string
  avatar_url?: string
  token: string
}

export interface LoginResponse {
  success: boolean
  message: string
  data?: {
    user: UserInfo
    token: string
    expires_at: string
  }
  need_register?: boolean
}

export type LoginType = 'username' | 'phone' | 'email'

export const useUserStore = defineStore('user', () => {
  const user = ref<UserInfo | null>(null)
  const token = ref(localStorage.getItem('token') || '')

  const isLoggedIn = computed(() => !!token.value && !!user.value)
  /** 访客身份：用于顶栏显示「访客」并隐藏账号类操作。 */
  const isGuest = computed(() => user.value?.role === 'guest')

  async function loginByUsername(username: string, password: string): Promise<{ success: boolean; needRegister?: boolean; message?: string }> {
    try {
      const response = await authApi.loginByUsername(username, password)

      if (response.success && response.data) {
        handleLoginSuccess(response.data)
        return { success: true }
      }
      return { 
        success: false, 
        needRegister: response.need_register || false,
        message: response.message || '登录失败'
      }
    } catch (error: any) {
      console.error('Login failed:', error)
      const responseData = error?.response?.data
      const message = responseData?.message || responseData?.detail || error?.message || '登录失败'
      return { 
        success: false, 
        needRegister: responseData?.need_register || false,
        message
      }
    }
  }

  async function loginByPhone(phone: string, code: string): Promise<{ success: boolean; needRegister?: boolean; message?: string }> {
    try {
      const response = await authApi.loginByPhone(phone, code)

      if (response.success && response.data) {
        handleLoginSuccess(response.data)
        return { success: true }
      }
      return { 
        success: false, 
        needRegister: response.need_register || false,
        message: response.message || '登录失败'
      }
    } catch (error: any) {
      console.error('Phone login failed:', error)
      const responseData = error?.response?.data
      const message = responseData?.message || responseData?.detail || error?.message || '登录失败'
      return { 
        success: false, 
        needRegister: responseData?.need_register || false,
        message
      }
    }
  }

  async function loginByEmail(email: string, password: string, code?: string): Promise<boolean> {
    try {
      const response = await authApi.loginByEmail(email, password, code)

      if (response.success && response.data) {
        return handleLoginSuccess(response.data)
      }
      return false
    } catch (error) {
      console.error('Email login failed:', error)
      return false
    }
  }

  /** 跳过登录：以访客身份进入（后端签发真实 token，非纯前端假登录）。 */
  async function loginAsGuest(): Promise<{ success: boolean; message?: string }> {
    try {
      const response = await authApi.guestLogin()
      if (response.success && response.data) {
        handleLoginSuccess(response.data)
        return { success: true }
      }
      return { success: false, message: response.message || '访客登录失败' }
    } catch (error: any) {
      console.error('Guest login failed:', error)
      const responseData = error?.response?.data
      const message =
        responseData?.message || responseData?.detail || error?.message || '访客登录失败'
      return { success: false, message }
    }
  }

  function handleLoginSuccess(data: { user: UserInfo; token: string; expires_at: string }): boolean {
    const userData = data.user
    userData.token = data.token
    user.value = userData
    token.value = data.token
    
    localStorage.setItem('token', token.value)
    localStorage.setItem('user', JSON.stringify(user.value))
    
    // 为新用户重新加载缓存（从用户专属的 localStorage key 读取）
    // 动态导入避免循环依赖
    import('@/stores/testcaseCache').then(({ useTestCaseCacheStore, useProjectStore }) => {
      const cacheStore = useTestCaseCacheStore()
      const projectStore = useProjectStore()
      cacheStore.reloadForCurrentUser()
      projectStore.reloadForCurrentUser()
    })
    return true
  }

  function logout() {
    user.value = null
    token.value = ''
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    // 清除当前用户的所有测试用例相关缓存
    clearAllUserCaches()
  }

  function initFromStorage() {
    const savedUser = localStorage.getItem('user')
    const savedToken = localStorage.getItem('token')
    
    if (savedUser && savedToken) {
      try {
        user.value = JSON.parse(savedUser)
        token.value = savedToken
      } catch {
        user.value = null
        token.value = ''
      }
    }
  }

  async function fetchCurrentUser() {
    if (!token.value) return
    try {
      const res = await authApi.getCurrentUser()
      if (res.success && res.data) {
        const userData = res.data
        userData.token = token.value
        user.value = userData
        localStorage.setItem('user', JSON.stringify(userData))
      }
    } catch {
      // 静默失败，使用本地缓存
    }
  }

  return {
    user,
    token,
    isLoggedIn,
    isGuest,
    loginByUsername,
    loginByPhone,
    loginByEmail,
    loginAsGuest,
    logout,
    initFromStorage,
    fetchCurrentUser
  }
})
