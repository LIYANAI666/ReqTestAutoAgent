/**
 * 通知的展示层翻译：把后端的 kind + params 翻成当前语言的文案与跳转路由。
 *
 * 为什么不在后端拼中文：应用支持中英切换，通知一旦落库成中文就再也切不回来。
 * 因此后端只存结构化字段，文案模板放在 i18n，`title` / `content` 仅作兜底。
 */
import { t } from '@/i18n'
import type { AppNotification } from '@/api/notification'

/** 取词条；词条缺失时回退后端快照，避免界面出现裸 key */
function pick(key: string, fallback: string, params?: Record<string, string | number>): string {
  const text = t(key, params)
  return text === key ? fallback : text
}

export function notificationTitle(item: AppNotification): string {
  return pick(`notify.kind.${item.kind}.title`, item.title || item.kind, item.params)
}

export function notificationBody(item: AppNotification): string {
  // skippedNote 让「跳过 N 条」这段在无跳过时整段消失，避免出现「0 条未通过校验」
  const params: Record<string, string | number> = { ...item.params }
  const skipped = Number(item.params?.skipped || 0)
  if ('skipped' in (item.params || {})) {
    params.skippedNote = skipped > 0 ? t('notify.extra.skipped', { count: skipped }) : ''
  }
  return pick(`notify.kind.${item.kind}.body`, item.content || '', params)
}

/** action_kind → 前端路由。后端不硬编码前端路径，映射留在这里。 */
export function notificationRoute(item: AppNotification): string | null {
  const target = item.action_target || item.task_id
  switch (item.action_kind) {
    case 'view_cases':
      return '/testcases'
    case 'recharge':
    case 'update_config':
    case 'check_config':
      return '/models'
    case 'review_mindmap':
    case 'open_task':
      return target ? `/mindmap-review?task=${encodeURIComponent(target)}` : '/mindmap-review'
    default:
      return null
  }
}

export function notificationActionLabel(item: AppNotification): string {
  const key = `notify.action.${item.action_kind || 'none'}`
  const text = t(key)
  return text === key ? '' : text
}

/** 级别 → Element Plus 图标名与语义色 token，供列表统一渲染 */
export function notificationTone(level: string): { color: string; bg: string } {
  switch (level) {
    case 'success':
      return { color: 'var(--rt-success)', bg: 'var(--rt-success-soft)' }
    case 'warning':
      return { color: 'var(--rt-warning)', bg: 'var(--rt-warning-soft)' }
    case 'error':
      return { color: 'var(--rt-danger)', bg: 'var(--rt-danger-soft)' }
    default:
      return { color: 'var(--rt-info)', bg: 'var(--rt-info-soft)' }
  }
}

/** 相对时间：近 7 天说「几分钟前」，更早直接给日期，避免「37 天前」这类不可读表达 */
export function formatRelativeTime(iso: string | null | undefined): string {
  if (!iso) return ''
  const time = new Date(iso)
  if (Number.isNaN(time.getTime())) return ''

  const diffMs = Date.now() - time.getTime()
  const minute = 60 * 1000
  const hour = 60 * minute
  const day = 24 * hour

  if (diffMs < minute) return t('time.justNow')
  if (diffMs < hour) return t('time.minutesAgo', { count: Math.floor(diffMs / minute) })
  if (diffMs < day) return t('time.hoursAgo', { count: Math.floor(diffMs / hour) })
  if (diffMs < 7 * day) return t('time.daysAgo', { count: Math.floor(diffMs / day) })

  const pad = (value: number) => String(value).padStart(2, '0')
  return `${time.getFullYear()}-${pad(time.getMonth() + 1)}-${pad(time.getDate())} ${pad(time.getHours())}:${pad(time.getMinutes())}`
}
