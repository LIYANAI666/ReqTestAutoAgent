import { del, get, post } from '@/utils/http'

export type NotificationLevel = 'info' | 'success' | 'warning' | 'error'

export interface AppNotification {
  id: string
  category: string
  /** 语义类型，如 task.completed / task.failed / task.review，前端据此选文案与图标 */
  kind: string
  level: NotificationLevel
  /** 中文兜底快照；正常渲染走 kind + params 的 i18n 模板 */
  title: string
  content: string
  params: Record<string, string | number>
  action_kind: string
  action_target: string
  task_id: string
  is_read: boolean
  created_at: string | null
  read_at: string | null
}

export interface NotificationList {
  items: AppNotification[]
  total: number
  unread: number
  limit: number
  offset: number
}

interface Envelope<T> {
  success: boolean
  data: T
}

export const notificationApi = {
  list(params: { only_unread?: boolean; limit?: number; offset?: number } = {}) {
    return get<Envelope<NotificationList>>('/notifications', { params })
  },

  unreadCount() {
    return get<Envelope<{ unread: number }>>('/notifications/unread-count')
  },

  markRead(id: string) {
    return post<Envelope<{ unread: number }>>(`/notifications/${id}/read`, {})
  },

  markReadBatch(ids: string[]) {
    return post<Envelope<{ updated: number; unread: number }>>('/notifications/read', { ids })
  },

  markAllRead() {
    return post<Envelope<{ updated: number; unread: number }>>('/notifications/read-all', {})
  },

  remove(id: string) {
    return del<Envelope<{ unread: number }>>(`/notifications/${id}`)
  },

  clearRead() {
    return del<Envelope<{ removed: number }>>('/notifications')
  }
}
