<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { icons } from '@/icons'

import { ElMessage } from 'element-plus'
import { authApi } from '@/api/auth'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const showProfile = ref(false)
const profileSaving = ref(false)
const profileActiveTab = ref<'basic' | 'contact' | 'security' | 'bio'>('basic')

const profileForm = ref({
  username: '',
  nickname: '',
  email: '',
  phone: '',
  bio: '',
  avatar_url: ''
})

// 头像本地上传
const avatarFileInput = ref<HTMLInputElement | null>(null)

function triggerAvatarUpload() {
  avatarFileInput.value?.click()
}

function handleAvatarFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  if (!file.type.startsWith('image/')) {
    ElMessage.error('请选择图片文件')
    return
  }
  if (file.size > 2 * 1024 * 1024) {
    ElMessage.error('图片大小不能超过2MB')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    profileForm.value.avatar_url = reader.result as string
  }
  reader.readAsDataURL(file)
}

// 密码修改表单
const pwdForm = ref({
  old_password: '',
  new_password: '',
  confirm_password: ''
})
const pwdSaving = ref(false)
const pwdErrors = ref<Record<string, string>>({})

// 表单验证
const formErrors = ref<Record<string, string>>({})

function validateEmail(val: string): string {
  if (!val) return ''
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)) return '邮箱格式不正确'
  return ''
}

function validatePhone(val: string): string {
  if (!val) return ''
  if (!/^1[3-9]\d{9}$/.test(val)) return '手机号格式不正确'
  return ''
}

function validatePwdForm(): boolean {
  const errs: Record<string, string> = {}
  if (!pwdForm.value.old_password) errs.old_password = '请输入旧密码'
  if (!pwdForm.value.new_password) errs.new_password = '请输入新密码'
  else if (pwdForm.value.new_password.length < 8) errs.new_password = '密码至少8位'
  else if (!/(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/.test(pwdForm.value.new_password)) errs.new_password = '需包含大小写字母和数字'
  if (!pwdForm.value.confirm_password) errs.confirm_password = '请确认新密码'
  else if (pwdForm.value.new_password !== pwdForm.value.confirm_password) errs.confirm_password = '两次密码不一致'
  pwdErrors.value = errs
  return Object.keys(errs).length === 0
}

function validateProfileForm(): boolean {
  const errs: Record<string, string> = {}
  const e = validateEmail(profileForm.value.email)
  if (e) errs.email = e
  const p = validatePhone(profileForm.value.phone)
  if (p) errs.phone = p
  formErrors.value = errs
  return Object.keys(errs).length === 0
}

const menuItems = [
  { path: '/generate/functional', name: '功能测试', icon: icons.CheckCircleIcon },
  { path: '/generate/stress', name: '压力测试', icon: icons.Wand2Icon },
  { path: '/generate/api', name: '接口测试', icon: icons.LayoutIcon },
  { path: '/generate/ui', name: 'UI测试', icon: icons.HomeIcon },
  { path: '/generate/security', name: '安全测试', icon: icons.LockIcon }
]

const isLoginPage = computed(() => route.path === '/login')
const currentUser = computed(() => userStore.user?.username || '用户')

const tabs = [
  { key: 'basic' as const, label: '基本资料' },
  { key: 'contact' as const, label: '联系方式' },
  { key: 'security' as const, label: '安全设置' },
  { key: 'bio' as const, label: '个人简介' }
]

function openProfile() {
  const u = userStore.user
  if (!u) return
  profileForm.value = {
    username: u.username || '',
    nickname: u.nickname || '',
    email: u.email || '',
    phone: u.phone || '',
    bio: u.bio || '',
    avatar_url: u.avatar_url || ''
  }
  pwdForm.value = { old_password: '', new_password: '', confirm_password: '' }
  formErrors.value = {}
  pwdErrors.value = {}
  profileActiveTab.value = 'basic'
  showProfile.value = true
}

function closeProfile() {
  showProfile.value = false
}

function resetProfile() {
  const u = userStore.user
  if (!u) return
  profileForm.value = {
    username: u.username || '',
    nickname: u.nickname || '',
    email: u.email || '',
    phone: u.phone || '',
    bio: u.bio || '',
    avatar_url: u.avatar_url || ''
  }
  formErrors.value = {}
}

async function saveProfile() {
  if (!validateProfileForm()) return
  profileSaving.value = true
  try {
    const res = await authApi.updateProfile(profileForm.value)
    if (res.success && res.data) {
      const u = userStore.user
      if (u) {
        u.username = res.data.username ?? u.username
        u.nickname = res.data.nickname ?? u.nickname
        u.email = res.data.email ?? u.email
        u.phone = res.data.phone ?? u.phone
        u.bio = res.data.bio ?? u.bio
        u.avatar_url = res.data.avatar_url ?? u.avatar_url
        localStorage.setItem('user', JSON.stringify(u))
      }
      ElMessage.success('个人信息已更新')
      showProfile.value = false
    } else {
      ElMessage.error(res.message || '更新失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '更新失败')
  } finally {
    profileSaving.value = false
  }
}

async function changePassword() {
  if (!validatePwdForm()) return
  pwdSaving.value = true
  try {
    await authApi.changePassword({
      old_password: pwdForm.value.old_password,
      new_password: pwdForm.value.new_password
    })
    ElMessage.success('密码修改成功')
    pwdForm.value = { old_password: '', new_password: '', confirm_password: '' }
    pwdErrors.value = {}
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '密码修改失败')
  } finally {
    pwdSaving.value = false
  }
}

function goHome() { router.push('/generate/functional') }

async function handleLogout() {
  userStore.logout()
  ElMessage.success('退出成功')
  router.push('/login')
}

userStore.initFromStorage()

onMounted(() => {
  userStore.fetchCurrentUser()
})
</script>

<template>
  <div v-if="isLoginPage" role="main">
    <router-view />
  </div>

  <div v-else class="layout-container" role="application" aria-label="测试用例智能生成Agent主界面">
    <el-header class="header" role="banner">
      <div class="header-left">
        <button class="header-brand" @click="goHome" aria-label="回到首页">
          <span class="header-title">测试用例智能生成Agent</span>
        </button>
      </div>
      <div class="header-right">
        <div class="user-badge" role="status" aria-label="当前用户信息" @click="openProfile" style="cursor: pointer">
          <div class="user-avatar">
            {{ currentUser.charAt(0).toUpperCase() }}
          </div>
          <div class="user-meta">
            <div class="user-name">{{ currentUser }}</div>
          </div>
        </div>
        <button class="logout-btn" @click="handleLogout" aria-label="退出登录" title="退出登录">
          <span class="logout-text">
            <span class="logout-char">退</span>
            <span class="logout-char">出</span>
          </span>
        </button>
      </div>
    </el-header>

    <div class="main-area">
      <el-aside :width="'260px'" class="aside" role="navigation" aria-label="侧边导航">
        <div class="nav-list">
          <div
            v-for="item in menuItems"
            :key="item.path"
            class="nav-item-wrapper"
            :class="{ 'nav-item-active': route.path.startsWith(item.path) }"
          >
            <component :is="item.icon" class="nav-icon-outside" aria-hidden="true" />
            <button
              class="nav-btn"
              :class="{ 'nav-btn-active': route.path.startsWith(item.path) }"
              @click="router.push(item.path)"
              :title="item.name"
            >
              <span class="nav-btn-text">{{ item.name }}</span>
            </button>
          </div>
          <!-- 测试用例库（含项目下拉） -->
          <div class="nav-item-wrapper" :class="{ 'nav-item-active': route.path.startsWith('/testcases') }">
            <component :is="icons.ListIcon" class="nav-icon-outside" aria-hidden="true" />
            <button
              class="nav-btn"
              :class="{ 'nav-btn-active': route.path.startsWith('/testcases') }"
              @click="router.push('/testcases')"
              title="测试用例库"
            >
              <span class="nav-btn-text">测试用例库</span>
            </button>
          </div>
        </div>
      </el-aside>

      <div class="main-layout">
        <!-- Profile Popup -->
        <transition name="popup-fade">
        <div v-if="showProfile" class="profile-overlay" @click.self="closeProfile">
          <div class="profile-popup">
            <div class="popup-arrow"></div>
            <!-- 头部 -->
            <div class="popup-header">
              <div class="popup-avatar">
                <img v-if="profileForm.avatar_url" :src="profileForm.avatar_url" class="avatar-img" alt="头像" @error="($event.target as HTMLImageElement).style.display='none'" />
                <span v-else class="avatar-letter">{{ currentUser.charAt(0).toUpperCase() }}</span>
              </div>
              <div class="popup-user-info">
                <div class="popup-username">{{ userStore.user?.username }}</div>
              </div>
            </div>
            <!-- 标签页 -->
            <div class="popup-tabs">
              <button
                v-for="tab in tabs"
                :key="tab.key"
                class="popup-tab"
                :class="{ 'popup-tab-active': profileActiveTab === tab.key }"
                @click="profileActiveTab = tab.key"
              >{{ tab.label }}</button>
            </div>
            <!-- 基本资料 -->
            <div v-show="profileActiveTab === 'basic'" class="popup-body">
              <div class="profile-field">
                <label class="field-label">头像</label>
                <div class="avatar-upload" @click="triggerAvatarUpload">
                  <div class="avatar-upload-preview">
                    <img v-if="profileForm.avatar_url" :src="profileForm.avatar_url" alt="头像" />
                    <span v-else class="avatar-upload-placeholder">{{ currentUser.charAt(0).toUpperCase() }}</span>
                  </div>
                  <span class="avatar-upload-hint">点击更换头像</span>
                </div>
                <input ref="avatarFileInput" type="file" accept="image/*" style="display:none" @change="handleAvatarFileChange" />
              </div>
              <div class="profile-field">
                <label class="field-label">用户名</label>
                <input v-model="profileForm.username" class="field-input" placeholder="请输入用户名" />
              </div>
            </div>
            <!-- 联系方式 -->
            <div v-show="profileActiveTab === 'contact'" class="popup-body">
              <div class="profile-field">
                <label class="field-label">邮箱</label>
                <input v-model="profileForm.email" class="field-input" :class="{ 'field-input-error': formErrors.email }" placeholder="请输入邮箱" type="email" @input="formErrors.email = validateEmail(profileForm.email)" />
                <span v-if="formErrors.email" class="field-error">{{ formErrors.email }}</span>
              </div>
              <div class="profile-field">
                <label class="field-label">手机号</label>
                <input v-model="profileForm.phone" class="field-input" :class="{ 'field-input-error': formErrors.phone }" placeholder="请输入手机号" @input="formErrors.phone = validatePhone(profileForm.phone)" />
                <span v-if="formErrors.phone" class="field-error">{{ formErrors.phone }}</span>
              </div>
            </div>
            <!-- 安全设置 -->
            <div v-show="profileActiveTab === 'security'" class="popup-body">
              <div class="profile-field">
                <label class="field-label">旧密码</label>
                <input v-model="pwdForm.old_password" class="field-input" :class="{ 'field-input-error': pwdErrors.old_password }" type="password" placeholder="请输入旧密码" />
                <span v-if="pwdErrors.old_password" class="field-error">{{ pwdErrors.old_password }}</span>
              </div>
              <div class="profile-field">
                <label class="field-label">新密码</label>
                <input v-model="pwdForm.new_password" class="field-input" :class="{ 'field-input-error': pwdErrors.new_password }" type="password" placeholder="8-20位，含大小写字母和数字" />
                <span v-if="pwdErrors.new_password" class="field-error">{{ pwdErrors.new_password }}</span>
              </div>
              <div class="profile-field">
                <label class="field-label">确认新密码</label>
                <input v-model="pwdForm.confirm_password" class="field-input" :class="{ 'field-input-error': pwdErrors.confirm_password }" type="password" placeholder="再次输入新密码" />
                <span v-if="pwdErrors.confirm_password" class="field-error">{{ pwdErrors.confirm_password }}</span>
              </div>
              <div class="pwd-actions">
                <button class="popup-btn popup-btn-save" :disabled="pwdSaving" @click="changePassword">
                  {{ pwdSaving ? '修改中...' : '修改密码' }}
                </button>
              </div>
            </div>
            <!-- 个人简介 -->
            <div v-show="profileActiveTab === 'bio'" class="popup-body">
              <div class="profile-field">
                <label class="field-label">个人简介</label>
                <textarea v-model="profileForm.bio" class="field-textarea" placeholder="介绍一下自己吧..." rows="5" maxlength="500"></textarea>
                <span class="field-hint">{{ (profileForm.bio || '').length }}/500</span>
              </div>
            </div>
            <!-- 底部按钮 -->
            <div class="popup-footer">
              <button class="popup-btn popup-btn-cancel" @click="closeProfile">取消</button>
              <button v-if="profileActiveTab !== 'security'" class="popup-btn popup-btn-reset" @click="resetProfile">重置</button>
              <button v-if="profileActiveTab !== 'security'" class="popup-btn popup-btn-save" :disabled="profileSaving" @click="saveProfile">
                {{ profileSaving ? '保存中...' : '保存' }}
              </button>
            </div>
          </div>
        </div>
        </transition>

        <el-main class="main-content" role="main">
          <router-view v-slot="{ Component, route }">
            <transition name="page-fade" mode="out-in">
              <component :is="Component" :key="route.path" />
            </transition>
          </router-view>
        </el-main>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ===== Layout ===== */
.layout-container {
  height: 100vh;
  flex-direction: column;
  background: #F4F7FA;
}

.main-area {
  display: flex;
  flex: 1;
  overflow: hidden;
}

/* ===== Header ===== */
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 28px !important;
  background: #ffffff !important;
  border-bottom: 1px solid #E8ECF1 !important;
  height: 56px !important;
  box-shadow: 0 1px 4px rgba(43, 72, 112, 0.06);
  flex-shrink: 0;
  z-index: 100;
}

.header-left { display: flex; align-items: center; gap: 4px; }
.header-right { display: flex; align-items: center; gap: 16px; }

/* Brand */
.header-brand {
  background: none;
  border: none;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
  transition: background 0.2s ease;
}
.header-brand:hover { background: #F0F4F9; }

.header-title {
  font-size: 17px;
  font-weight: 700;
  color: #1E2A3A;
  letter-spacing: 0.3px;
}

/* User badge */
.user-badge {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 12px 4px 4px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.2s ease;
}
.user-badge:hover { background: #F0F4F9; }

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: #2B4870;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
  font-size: 14px;
  font-weight: 600;
  box-shadow: 0 2px 6px rgba(43, 72, 112, 0.15);
}

.user-meta { min-width: 0; }
.user-name {
  font-weight: 600;
  font-size: 13px;
  color: #1E2A3A;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100px;
}
.user-role {
  font-size: 11px;
  color: #8896A7;
  line-height: 1.3;
}

/* ===== Logout ===== */
.logout-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 6px 10px;
  border: 1px solid #D1D7E0;
  background: #ffffff;
  border-radius: 8px;
  color: #4A5568;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  line-height: 1;
  transition: all 0.2s ease;
}
.logout-btn:hover {
  background: #FDF2F2;
  color: #D1453B;
  border-color: #F4C7C3;
}

.logout-text {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.1;
  gap: 0;
}

.logout-char {
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
}

/* ===== Sidebar ===== */
.aside {
  display: flex;
  flex-direction: column;
  background: transparent !important;
  border-right: 1px solid #E8ECF1 !important;
  padding: 20px 16px;
  width: 260px;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}

.nav-item-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}

.nav-icon-outside {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  color: #8896A7;
  transition: color 0.25s ease, transform 0.25s ease;
}

.nav-item-wrapper:hover .nav-icon-outside {
  color: #2B4870;
  transform: scale(1.06);
}

.nav-item-active .nav-icon-outside {
  color: #2B4870;
}

/* ===== Nav Buttons (like logout) ===== */
.nav-btn {
  flex: 1;
  display: flex;
  align-items: center;
  padding: 8px 14px;
  border: 1px solid #D1D7E0;
  background: transparent;
  border-radius: 8px;
  color: #4A5568;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  text-align: left;
  line-height: 1.4;
}

.nav-btn:hover {
  border-color: #2B4870;
  color: #2B4870;
  background: #F8FAFC;
}

.nav-btn-active {
  border-color: #2B4870;
  background: #2B4870;
  color: #fff;
}

.nav-btn-active:hover {
  background: #1E3454;
  border-color: #1E3454;
  color: #fff;
}

.nav-btn-text { font-size: 14px; font-weight: 500; white-space: nowrap; }
.nav-arrow { margin-left: auto; font-size: 11px; color: #8896A7; transition: transform 0.2s; }

/* ===== Project Dropdown ===== */
.project-dropdown {
  display: flex; flex-direction: column; gap: 4px;
  margin: -4px 0 0 26px; padding: 4px 0;
}
.project-empty { font-size: 12px; color: #8896A7; padding: 6px 8px; font-style: italic; }
.project-item {
  display: block; width: 100%;
  padding: 6px 12px; border: none; border-radius: 6px;
  background: transparent; color: #4A5568; font-size: 13px;
  text-align: left; cursor: pointer; transition: all 0.15s;
}
.project-item:hover { background: #E8EDF5; color: #2B4870; }

/* ===== Main Layout ===== */
.main-layout {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* ===== Main Content ===== */
.main-content {
  padding: 24px 28px !important;
  background: #F4F7FA !important;
  overflow-y: auto;
  flex: 1;
}

/* ===== Responsive ===== */
@media (max-width: 768px) {
  .aside { width: 64px !important; padding: 12px 0; }
  .header-title { font-size: 15px; }
  .header { padding: 0 16px !important; }
  .main-content { padding: 16px !important; }
  .user-meta { display: none; }
  .logout-text { display: inline; }
  .logout-btn { padding: 6px 8px; }
}

@media (min-width: 769px) {
  .logout-text { display: inline; }
}

/* ===== Profile Popup ===== */
.profile-overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
}

.profile-popup {
  position: absolute;
  top: 56px;
  right: 24px;
  width: 420px;
  background: #fff;
  border: 1px solid #E8ECF1;
  border-radius: 12px;
  box-shadow: 0 8px 30px rgba(43, 72, 112, 0.12);
  z-index: 1001;
}

.popup-arrow {
  position: absolute;
  top: -6px;
  right: 60px;
  width: 12px;
  height: 12px;
  background: #fff;
  border-left: 1px solid #E8ECF1;
  border-top: 1px solid #E8ECF1;
  transform: rotate(45deg);
}

.popup-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px 12px;
  border-bottom: 1px solid #F0F4F9;
}

.popup-avatar {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: #2B4870;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(43, 72, 112, 0.18);
  overflow: hidden;
}

.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-letter {
  font-size: 20px;
  font-weight: 700;
}

.popup-username { font-size: 15px; font-weight: 600; color: #1E2A3A; }
.popup-role { font-size: 12px; color: #8896A7; margin-top: 2px; }

/* ===== Tabs ===== */
.popup-tabs {
  display: flex;
  border-bottom: 1px solid #F0F4F9;
  padding: 0 16px;
}

.popup-tab {
  flex: 1;
  padding: 10px 4px;
  border: none;
  background: none;
  font-size: 13px;
  color: #8896A7;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: all 0.2s;
  font-weight: 500;
}

.popup-tab:hover { color: #2B4870; }

.popup-tab-active {
  color: #2B4870;
  border-bottom-color: #2B4870;
}

.popup-body { padding: 16px 20px; max-height: 320px; overflow-y: auto; }

.profile-field { margin-bottom: 14px; }
.profile-field:last-child { margin-bottom: 0; }

/* ===== Avatar Upload ===== */
.avatar-upload {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  padding: 8px;
  border-radius: 8px;
  transition: background 0.2s;
}
.avatar-upload:hover {
  background: #F0F4F9;
}

.avatar-upload-preview {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  background: #2B4870;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(43, 72, 112, 0.15);
}
.avatar-upload-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-upload-placeholder {
  font-size: 22px;
  font-weight: 700;
  color: #fff;
}

.avatar-upload-hint {
  font-size: 12px;
  color: #8896A7;
  transition: color 0.2s;
}
.avatar-upload:hover .avatar-upload-hint {
  color: #2B4870;
}

.field-label {
  display: block;
  font-size: 12px;
  font-weight: 500;
  color: #4A5568;
  margin-bottom: 4px;
}

.field-input {
  width: 100%;
  height: 36px;
  padding: 0 10px;
  border: 1px solid #E8ECF1;
  border-radius: 6px;
  font-size: 13px;
  color: #1E2A3A;
  background: #F8FAFC;
  outline: none;
  transition: border-color 0.2s;
  box-sizing: border-box;
}

.field-input:focus { border-color: #2B4870; background: #fff; }
.field-input::placeholder { color: #B0BAC9; }

.field-input-error {
  border-color: #E74C3C !important;
  background: #FFF8F8 !important;
}

.field-error {
  display: block;
  font-size: 11px;
  color: #E74C3C;
  margin-top: 3px;
  line-height: 1.3;
}

.field-textarea {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid #E8ECF1;
  border-radius: 6px;
  font-size: 13px;
  color: #1E2A3A;
  background: #F8FAFC;
  outline: none;
  resize: vertical;
  min-height: 80px;
  transition: border-color 0.2s;
  box-sizing: border-box;
  font-family: inherit;
  line-height: 1.5;
}

.field-textarea:focus { border-color: #2B4870; background: #fff; }
.field-textarea::placeholder { color: #B0BAC9; }

.field-hint {
  display: block;
  text-align: right;
  font-size: 11px;
  color: #B0BAC9;
  margin-top: 3px;
}

.pwd-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 4px;
}

.popup-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 12px 20px 16px;
  border-top: 1px solid #F0F4F9;
}

.popup-btn {
  padding: 7px 18px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  transition: all 0.2s;
}

.popup-btn-cancel {
  background: #F0F4F9;
  color: #4A5568;
}
.popup-btn-cancel:hover { background: #E8ECF1; }

.popup-btn-reset {
  background: #FDF2F2;
  color: #D1453B;
}
.popup-btn-reset:hover { background: #FBE7E5; }

.popup-btn-save {
  background: #2B4870;
  color: #fff;
}
.popup-btn-save:hover { background: #1E3454; }
.popup-btn-save:disabled { opacity: 0.6; cursor: not-allowed; }

/* ===== Popup Fade Transition ===== */
.popup-fade-enter-active {
  transition: opacity 0.2s ease;
}
.popup-fade-enter-active .profile-popup {
  animation: popup-scale-in 0.25s cubic-bezier(0.22, 0.61, 0.36, 1);
}
.popup-fade-leave-active {
  transition: opacity 0.15s ease;
}
.popup-fade-leave-active .profile-popup {
  animation: popup-scale-out 0.15s ease forwards;
}
.popup-fade-enter-from,
.popup-fade-leave-to {
  opacity: 0;
}
@keyframes popup-scale-in {
  from { opacity: 0; transform: scale(0.92) translateY(-6px); }
  to { opacity: 1; transform: scale(1) translateY(0); }
}
@keyframes popup-scale-out {
  from { opacity: 1; transform: scale(1) translateY(0); }
  to { opacity: 0; transform: scale(0.92) translateY(-6px); }
}
</style>
