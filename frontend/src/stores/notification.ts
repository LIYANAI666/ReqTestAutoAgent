/**
 * 通知中心状态
 *
 * 轮询策略：30 秒一次只拉「未读数 + 首屏列表」，成本极低；
 * 页面重新可见时立刻刷新一次（切回来看到的是最新状态）。
 * 轮询失败一律静默——通知拉不到不该给用户弹错误。
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { notificationApi, type AppNotification } from '@/api/notification'

const POLL_INTERVAL = 30_000
const PREVIEW_SIZE = 8

export const useNotificationStore = defineStore('notification', () => {
  const items = ref<AppNotification[]>([])
  const unread = ref(0)
  const total = ref(0)
  const loading = ref(false)
  const loaded = ref(false)

  let timer: number | null = null
  let visibilityBound = false

  const hasUnread = computed(() => unread.value > 0)
  const badgeText = computed(() => (unread.value > 99 ? '99+' : String(unread.value)))

  async function fetchUnread() {
    try {
      const res = await notificationApi.unreadCount()
      unread.value = res.data.unread
    } catch {
      // 静默：网络抖动不影响界面
    }
  }

  /** 拉取首屏列表（铃铛下拉用） */
  async function refreshPreview() {
    try {
      const res = await notificationApi.list({ limit: PREVIEW_SIZE })
      items.value = res.data.items
      unread.value = res.data.unread
      total.value = res.data.total
      loaded.value = true
    } catch {
      // 静默
    }
  }

  /** 通知中心整页用：支持分页与只看未读 */
  async function fetchPage(params: { only_unread?: boolean; limit?: number; offset?: number } = {}) {
    loading.value = true
    try {
      const res = await notificationApi.list({
        only_unread: params.only_unread,
        limit: params.limit ?? 20,
        offset: params.offset ?? 0
      })
      unread.value = res.data.unread
      total.value = res.data.total
      loaded.value = true
      return res.data
    } finally {
      loading.value = false
    }
  }

  async function markRead(id: string) {
    const target = items.value.find((item) => item.id === id)
    if (target?.is_read) return
    try {
      const res = await notificationApi.markRead(id)
      if (target) {
        target.is_read = true
        target.read_at = new Date().toISOString()
      }
      unread.value = res.data.unread
    } catch {
      // 静默
    }
  }

  async function markAllRead() {
    if (!unread.value) return 0
    try {
      const res = await notificationApi.markAllRead()
      items.value.forEach((item) => {
        item.is_read = true
      })
      unread.value = 0
      return res.data.updated
    } catch {
      return 0
    }
  }

  async function remove(id: string) {
    try {
      const res = await notificationApi.remove(id)
      items.value = items.value.filter((item) => item.id !== id)
      total.value = Math.max(total.value - 1, 0)
      unread.value = res.data.unread
      return true
    } catch {
      return false
    }
  }

  async function clearRead() {
    try {
      const res = await notificationApi.clearRead()
      items.value = items.value.filter((item) => !item.is_read)
      total.value = Math.max(total.value - res.data.removed, 0)
      return res.data.removed
    } catch {
      return 0
    }
  }

  async function refresh() {
    await Promise.all([fetchUnread(), refreshPreview()])
  }

  function startPolling() {
    if (timer !== null) return
    void refresh()
    timer = window.setInterval(() => {
      void refresh()
    }, POLL_INTERVAL)

    if (!visibilityBound && typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', onVisible)
      visibilityBound = true
    }
  }

  function onVisible() {
    if (document.visibilityState === 'visible') void refresh()
  }

  function stopPolling() {
    if (timer !== null) {
      window.clearInterval(timer)
      timer = null
    }
    if (visibilityBound && typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', onVisible)
      visibilityBound = false
    }
  }

  /** 退出登录时清空，避免下一个账号看到上一个账号的通知 */
  function reset() {
    stopPolling()
    items.value = []
    unread.value = 0
    total.value = 0
    loaded.value = false
  }

  return {
    items,
    unread,
    total,
    loading,
    loaded,
    hasUnread,
    badgeText,
    fetchUnread,
    refreshPreview,
    fetchPage,
    markRead,
    markAllRead,
    remove,
    clearRead,
    refresh,
    startPolling,
    stopPolling,
    reset
  }
})
