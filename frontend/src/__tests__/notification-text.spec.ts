import { afterEach, describe, expect, it } from 'vitest'
import { setLocale } from '@/i18n'
import {
  formatRelativeTime,
  notificationActionLabel,
  notificationBody,
  notificationRoute,
  notificationTitle
} from '@/utils/notificationText'
import type { AppNotification } from '@/api/notification'

function makeItem(overrides: Partial<AppNotification> = {}): AppNotification {
  return {
    id: 'n1',
    category: 'task',
    kind: 'task.completed',
    level: 'success',
    title: '用例生成完成',
    content: '共入库 12 条用例',
    params: { saved: 12, skipped: 0 },
    action_kind: 'view_cases',
    action_target: 'GR-1',
    task_id: 'GR-1',
    is_read: false,
    created_at: new Date().toISOString(),
    read_at: null,
    ...overrides
  }
}

afterEach(() => {
  setLocale('zh-CN')
})

describe('通知文案渲染', () => {
  it('按 kind 渲染中文标题与正文', () => {
    const item = makeItem()
    expect(notificationTitle(item)).toBe('用例生成完成')
    expect(notificationBody(item)).toBe('共入库 12 条用例')
  })

  it('有跳过条数时追加说明', () => {
    const item = makeItem({ params: { saved: 9, skipped: 3 } })
    expect(notificationBody(item)).toBe('共入库 9 条用例，3 条未通过校验未入库')
  })

  it('切换英文后同一通知渲染英文', () => {
    setLocale('en-US')
    const item = makeItem()
    expect(notificationTitle(item)).toBe('Test cases generated')
    expect(notificationBody(item)).toBe('12 cases saved')
  })

  it('未知 kind 回退后端快照，不出现裸 key', () => {
    const item = makeItem({ kind: 'task.unknown', title: '后端兜底标题', content: '后端兜底内容' })
    expect(notificationTitle(item)).toBe('后端兜底标题')
    expect(notificationBody(item)).toBe('后端兜底内容')
  })

  it('失败通知正文取后端 reason', () => {
    const item = makeItem({
      kind: 'task.failed',
      level: 'error',
      params: { code: 'insufficient_balance', reason: '账户余额不足，请充值后重试' },
      content: '账户余额不足，请充值后重试'
    })
    expect(notificationTitle(item)).toBe('任务执行失败')
    expect(notificationBody(item)).toBe('账户余额不足，请充值后重试')
  })
})

describe('通知跳转映射', () => {
  it('view_cases → 用例库', () => {
    expect(notificationRoute(makeItem())).toBe('/testcases')
  })

  it('recharge → 模型管理', () => {
    expect(notificationRoute(makeItem({ action_kind: 'recharge' }))).toBe('/models')
  })

  it('review_mindmap 带任务号深链到审核页', () => {
    const item = makeItem({ action_kind: 'review_mindmap', action_target: 'GR-9', task_id: 'GR-9' })
    expect(notificationRoute(item)).toBe('/mindmap-review?task=GR-9')
  })

  it('无动作语义时返回 null', () => {
    expect(notificationRoute(makeItem({ action_kind: 'contact' }))).toBeNull()
  })

  it('动作文案跟随语言', () => {
    expect(notificationActionLabel(makeItem())).toBe('查看用例')
    setLocale('en-US')
    expect(notificationActionLabel(makeItem())).toBe('View cases')
  })
})

describe('相对时间', () => {
  it('一分钟内显示「刚刚」', () => {
    expect(formatRelativeTime(new Date().toISOString())).toBe('刚刚')
  })

  it('分钟级与小时级', () => {
    const now = Date.now()
    expect(formatRelativeTime(new Date(now - 5 * 60 * 1000).toISOString())).toBe('5 分钟前')
    expect(formatRelativeTime(new Date(now - 3 * 3600 * 1000).toISOString())).toBe('3 小时前')
  })

  it('超过 7 天回退成具体日期', () => {
    const old = new Date(Date.now() - 30 * 24 * 3600 * 1000)
    expect(formatRelativeTime(old.toISOString())).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/)
  })

  it('空值与非法值返回空串', () => {
    expect(formatRelativeTime(null)).toBe('')
    expect(formatRelativeTime('not-a-date')).toBe('')
  })
})
