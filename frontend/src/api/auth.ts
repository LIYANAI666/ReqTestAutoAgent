import { get, post, put, del } from '@/utils/http'
import type { UserInfo } from '@/stores/user'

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

export interface SendCodeResponse {
  success: boolean
  message: string
  data: {
    phone?: string
    email?: string
    expire_in: number
  }
}

export const authApi = {
  // 访客登录（登录页「跳过登录」）：后端签发真实 token，数据落在共享访客账号内
  guestLogin(): Promise<LoginResponse> {
    return post('/auth/guest', {})
  },

  // 用户名+密码登录
  loginByUsername(username: string, password: string): Promise<LoginResponse> {
    return post('/auth/login', { username, password })
  },

  // 手机号+验证码登录
  loginByPhone(phone: string, code: string): Promise<LoginResponse> {
    return post('/auth/login/phone', { phone, code })
  },

  // 邮箱+密码登录
  loginByEmail(email: string, password: string, code?: string): Promise<LoginResponse> {
    return post('/auth/login/email', { email, password, code })
  },

  // 发送短信验证码（带图形验证码）
  sendSmsCode(data: { phone: string; captcha: string }): Promise<SendCodeResponse> {
    return post('/auth/send-sms-code', data)
  },

  // 发送邮箱验证码
  sendEmailCode(email: string): Promise<SendCodeResponse> {
    return post('/auth/send-email-code', { email })
  },

  // 用户注册
  register(data: {
    phone: string
    sms_code: string
    username?: string
    email?: string
    password: string
    nickname?: string
  }): Promise<{ success: boolean; message: string; data?: UserInfo }> {
    return post('/auth/register', data)
  },

  // 获取当前用户信息
  getCurrentUser(): Promise<{ success: boolean; message: string; data: UserInfo }> {
    return get('/auth/me')
  },

  // 更新个人信息
  updateProfile(data: {
    username?: string
    nickname?: string
    real_name?: string
    department?: string
    email?: string
    phone?: string
    bio?: string
    avatar_url?: string
  }): Promise<{ success: boolean; message: string; data?: UserInfo }> {
    return put('/auth/me', data)
  },

  // 修改密码
  changePassword(data: {
    old_password: string
    new_password: string
  }): Promise<{ success: boolean; message: string }> {
    return put('/auth/me/password', data)
  },

  // ============ 用户草稿管理 ============

  // 保存用户信息草稿（不持久化）
  saveDraft(data: {
    nickname?: string
    real_name?: string
    department?: string
    email?: string
    phone?: string
    bio?: string
    avatar_url?: string
  }): Promise<{ success: boolean; message: string; data: any }> {
    return put('/auth/me/draft', data)
  },

  // 获取当前用户草稿
  getDraft(): Promise<{ success: boolean; message: string; data: { draft: any; has_draft: boolean } }> {
    return get('/auth/me/draft')
  },

  // 确认保存草稿
  commitDraft(): Promise<{ success: boolean; message: string; data: any }> {
    return post('/auth/me/draft/save')
  },

  // 丢弃草稿
  discardDraft(): Promise<{ success: boolean; message: string }> {
    return del('/auth/me/draft')
  }
}
