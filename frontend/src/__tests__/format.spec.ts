import { describe, expect, it } from 'vitest'
import { formatDate, formatDateTime } from '@/utils/format'

describe('formatDateTime', () => {
  it('空值统一返回占位符', () => {
    expect(formatDateTime(null)).toBe('-')
    expect(formatDateTime(undefined)).toBe('-')
    expect(formatDateTime('')).toBe('-')
  })

  it('无法解析的值原样返回', () => {
    expect(formatDateTime('not-a-date')).toBe('not-a-date')
  })

  it('按本地时区输出到分钟', () => {
    const local = new Date(2026, 0, 5, 9, 7, 3)
    expect(formatDateTime(local.toISOString())).toBe('2026-01-05 09:07')
  })
})

describe('formatDate', () => {
  it('仅保留日期部分', () => {
    expect(formatDate('2026-11-19T14:30:00')).toBe('2026-11-19')
  })

  it('空值返回空字符串，便于筛选比较', () => {
    expect(formatDate(null)).toBe('')
    expect(formatDate(undefined)).toBe('')
  })
})
