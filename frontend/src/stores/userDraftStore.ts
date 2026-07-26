/**
 * 用户草稿状态管理 Store
 *
 * 管理用户个人信息的草稿编辑流程：
 * 1. 编辑时自动保存草稿到后端（不持久化到UserEntity）
 * 2. 点击"保存"→提交草稿到UserEntity
 * 3. 点击"取消"→丢弃草稿，恢复原始值
 * 4. 未保存的草稿不影响下次登录回显
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { ElMessage } from 'element-plus'

export interface UserDraftData {
  nickname?: string
  real_name?: string
  department?: string
  email?: string
  phone?: string
  bio?: string
  avatar_url?: string
}

export const useUserDraftStore = defineStore('userDraft', () => {
  const draftData = ref<UserDraftData>({})
  const hasDraft = ref(false)
  const isSaving = ref(false)
  const isCommitting = ref(false)
  const originalData = ref<UserDraftData>({})

  const isModified = computed(() => {
    return Object.keys(draftData.value).some(key => {
      const k = key as keyof UserDraftData
      return draftData.value[k] !== originalData.value[k]
    })
  })

  /** 加载草稿（如果有的话覆盖当前值） */
  async function loadDraft() {
    try {
      const res = await authApi.getDraft()
      if (res.success && res.data) {
        hasDraft.value = res.data.has_draft
        if (res.data.draft) {
          draftData.value = { ...res.data.draft }
        }
      }
    } catch {
      // 静默失败
    }
  }

  /** 初始化：从当前用户信息加载原始值 */
  function initFromUser() {
    const userStore = useUserStore()
    const user = userStore.user
    if (user) {
      const base: UserDraftData = {
        nickname: user.nickname || '',
        real_name: user.real_name || '',
        department: user.department || '',
        email: user.email || '',
        phone: user.phone || '',
        bio: user.bio || '',
        avatar_url: user.avatar_url || ''
      }
      originalData.value = { ...base }
      // 如果没有草稿覆盖，用原始值
      if (!hasDraft.value) {
        draftData.value = { ...base }
      }
    }
  }

  /** 更新草稿字段（自动保存到后端草稿表） */
  async function updateField(field: keyof UserDraftData, value: string) {
    draftData.value[field] = value
    await autoSaveDraft()
  }

  /** 自动保存草稿（防抖由调用方处理） */
  async function autoSaveDraft() {
    if (isSaving.value) return
    isSaving.value = true
    try {
      const res = await authApi.saveDraft(draftData.value)
      if (res.success) {
        hasDraft.value = true
      }
    } catch {
      // 静默失败
    } finally {
      isSaving.value = false
    }
  }

  /** 手动保存草稿 */
  async function saveDraft() {
    isSaving.value = true
    try {
      const res = await authApi.saveDraft(draftData.value)
      if (res.success) {
        hasDraft.value = true
        ElMessage.success('草稿已自动保存')
      }
      return res.success
    } catch {
      ElMessage.error('草稿保存失败')
      return false
    } finally {
      isSaving.value = false
    }
  }

  /** 确认保存：将草稿持久化到UserEntity */
  async function commitDraft() {
    isCommitting.value = true
    try {
      const res = await authApi.commitDraft()
      if (res.success) {
        // 更新用户Store
        const userStore = useUserStore()
        if (res.data && userStore.user) {
          Object.assign(userStore.user, res.data)
          localStorage.setItem('user', JSON.stringify(userStore.user))
        }
        hasDraft.value = false
        originalData.value = { ...draftData.value }
        ElMessage.success('个人信息已保存')
        return true
      }
      return false
    } catch (err: any) {
      const msg = err?.response?.data?.detail || '保存失败'
      ElMessage.error(msg)
      return false
    } finally {
      isCommitting.value = false
    }
  }

  /** 丢弃草稿：恢复原始值 */
  async function discardDraft() {
    try {
      await authApi.discardDraft()
      draftData.value = { ...originalData.value }
      hasDraft.value = false
      ElMessage.info('已撤销修改')
    } catch {
      // 即使后端删除失败，前端也恢复
      draftData.value = { ...originalData.value }
      hasDraft.value = false
      ElMessage.info('已撤销修改')
    }
  }

  /** 重置所有状态 */
  function reset() {
    draftData.value = {}
    hasDraft.value = false
    originalData.value = {}
    isSaving.value = false
    isCommitting.value = false
  }

  return {
    draftData,
    hasDraft,
    isSaving,
    isCommitting,
    originalData,
    isModified,
    loadDraft,
    initFromUser,
    updateField,
    autoSaveDraft,
    saveDraft,
    commitDraft,
    discardDraft,
    reset
  }
})