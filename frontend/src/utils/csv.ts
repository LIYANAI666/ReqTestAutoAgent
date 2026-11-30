/**
 * CSV 导出公共工具
 * 统一处理引号转义与 UTF-8 BOM，避免 Excel 打开中文乱码
 */
export function downloadCsv(filename: string, rows: string[][]): void {
  const content = rows
    .map((row) => row.map((cell) => `"${(cell ?? '').replace(/"/g, '""')}"`).join(','))
    .join('\r\n')
  const blob = new Blob([`\uFEFF${content}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}
