/** 时间展示统一格式化，避免各页面重复实现 */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`
}

/** 仅保留日期部分，用于列表筛选 */
export function formatDate(value: string | null | undefined): string {
  if (!value) return ''
  return value.slice(0, 10)
}
