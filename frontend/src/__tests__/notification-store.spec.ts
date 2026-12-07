import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/notification', () => ({
  notificationApi: {
    list: vi.fn(),
    unreadCount: vi.fn(),
    markRead: vi.fn(),
    markReadBatch: vi.fn(),
    markAllRead: vi.fn(),
    remove: vi.fn(),
    clearRead: vi.fn()
  }
}))

import { useNotificationStore } from '@/stores/notification'
import { notificationApi } from '@/api/notification'
import type { AppNotification } from '@/api/notification'

function makeItem(overrides: Partial<AppNotification> = {}): AppNotification {
  return {
    id: 'n1',
    category: 'task',
    kind: 'task.completed',
    level: 'success',
    title: '用例生成完成',
    content: '共入库 12 条用例',
    params: { saved: 12 },
    action_kind: 'view_cases',
    action_target: 'GR-1',
    task_id: 'GR-1',
    is_read: false,
    created_at: new Date().toISOString(),
    read_at: null,
    ...overrides
  }
}

const listResult = (items: AppNotification[], unread = items.length) => ({
  success: true,
  data: { items, total: items.length, unread, limit: 8, offset: 0 }
})

describe('notification store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('refreshPreview 同步列表与未读数', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem(), makeItem({ id: 'n2' })], 2))

    const store = useNotificationStore()
    await store.refreshPreview()

    expect(store.items).toHaveLength(2)
    expect(store.unread).toBe(2)
    expect(store.hasUnread).toBe(true)
    expect(store.badgeText).toBe('2')
  })

  it('未读超过 99 时徽标显示 99+', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem()], 128))

    const store = useNotificationStore()
    await store.refreshPreview()

    expect(store.badgeText).toBe('99+')
  })

  it('单条已读后本地状态与未读数一起更新', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem()], 1))
    vi.mocked(notificationApi.markRead).mockResolvedValue({ success: true, data: { unread: 0 } })

    const store = useNotificationStore()
    await store.refreshPreview()
    await store.markRead('n1')

    expect(store.items[0].is_read).toBe(true)
    expect(store.unread).toBe(0)
  })

  it('已读的通知不会重复请求后端', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(
      listResult([makeItem({ is_read: true })], 0)
    )

    const store = useNotificationStore()
    await store.refreshPreview()
    await store.markRead('n1')

    expect(notificationApi.markRead).not.toHaveBeenCalled()
  })

  it('全部已读把未读清零并返回更新条数', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem(), makeItem({ id: 'n2' })], 2))
    vi.mocked(notificationApi.markAllRead).mockResolvedValue({
      success: true,
      data: { updated: 2, unread: 0 }
    })

    const store = useNotificationStore()
    await store.refreshPreview()
    const updated = await store.markAllRead()

    expect(updated).toBe(2)
    expect(store.unread).toBe(0)
    expect(store.items.every((item) => item.is_read)).toBe(true)
  })

  it('删除通知后从列表移除并刷新未读数', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem(), makeItem({ id: 'n2' })], 2))
    vi.mocked(notificationApi.remove).mockResolvedValue({ success: true, data: { unread: 1 } })

    const store = useNotificationStore()
    await store.refreshPreview()
    const ok = await store.remove('n1')

    expect(ok).toBe(true)
    expect(store.items.map((item) => item.id)).toEqual(['n2'])
    expect(store.unread).toBe(1)
  })

  it('清空已读只移除已读项', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(
      listResult([makeItem({ is_read: true }), makeItem({ id: 'n2' })], 1)
    )
    vi.mocked(notificationApi.clearRead).mockResolvedValue({ success: true, data: { removed: 1 } })

    const store = useNotificationStore()
    await store.refreshPreview()
    const removed = await store.clearRead()

    expect(removed).toBe(1)
    expect(store.items.map((item) => item.id)).toEqual(['n2'])
  })

  it('轮询失败不抛异常也不清空已有数据', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem()], 1))

    const store = useNotificationStore()
    await store.refreshPreview()

    vi.mocked(notificationApi.list).mockRejectedValue(new Error('network'))
    vi.mocked(notificationApi.unreadCount).mockRejectedValue(new Error('network'))

    await expect(store.refresh()).resolves.toBeUndefined()
    expect(store.items).toHaveLength(1)
  })

  it('reset 清空状态并停止轮询', async () => {
    vi.mocked(notificationApi.list).mockResolvedValue(listResult([makeItem()], 1))

    const store = useNotificationStore()
    await store.refreshPreview()
    store.startPolling()
    store.reset()

    expect(store.items).toHaveLength(0)
    expect(store.unread).toBe(0)
    expect(store.loaded).toBe(false)
  })
})
