/**
 * 用例版本快照对比
 * 快照键以后端 TestCaseEntity.to_dict() 为准（使用 steps 而非前端展示字段 test_steps）
 */

export interface SnapshotDiffRow {
  field: string
  /** i18n 文案键，由视图层翻译 */
  labelKey: string
  before: string
  after: string
  changed: boolean
}

export const SNAPSHOT_FIELDS: Array<{ field: string; labelKey: string }> = [
  { field: 'title', labelKey: 'caseDetail.version.field.title' },
  { field: 'description', labelKey: 'caseDetail.version.field.description' },
  { field: 'priority', labelKey: 'caseDetail.version.field.priority' },
  { field: 'status', labelKey: 'caseDetail.version.field.status' },
  { field: 'module', labelKey: 'caseDetail.version.field.module' },
  { field: 'preconditions', labelKey: 'caseDetail.version.field.preconditions' },
  { field: 'steps', labelKey: 'caseDetail.version.field.steps' },
  { field: 'postconditions', labelKey: 'caseDetail.version.field.postconditions' },
  { field: 'test_data', labelKey: 'caseDetail.version.field.testData' },
  { field: 'expected_result', labelKey: 'caseDetail.version.field.expectedResult' }
]

/** 把任意字段值统一格式化为可比较、可展示的文本 */
export function formatSnapshotValue(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (Array.isArray(value)) {
    return value
      .map((item) => (typeof item === 'string' ? item : JSON.stringify(item)))
      .join('\n')
  }
  if (typeof value === 'object') {
    return JSON.stringify(value, null, 2)
  }
  return String(value)
}

/** 逐字段对比两份快照，返回全部已定义字段的差异行 */
export function diffSnapshots(
  before: Record<string, unknown> | null | undefined,
  after: Record<string, unknown> | null | undefined
): SnapshotDiffRow[] {
  const left = before ?? {}
  const right = after ?? {}
  return SNAPSHOT_FIELDS.map(({ field, labelKey }) => {
    const beforeText = formatSnapshotValue(left[field])
    const afterText = formatSnapshotValue(right[field])
    return {
      field,
      labelKey,
      before: beforeText,
      after: afterText,
      changed: beforeText !== afterText
    }
  })
}
