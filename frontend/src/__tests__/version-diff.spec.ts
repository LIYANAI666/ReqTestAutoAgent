import { describe, expect, it } from 'vitest'
import { diffSnapshots, formatSnapshotValue } from '@/utils/versionDiff'

describe('formatSnapshotValue', () => {
  it('空值统一为空字符串', () => {
    expect(formatSnapshotValue(null)).toBe('')
    expect(formatSnapshotValue(undefined)).toBe('')
  })

  it('数组按行拼接', () => {
    expect(formatSnapshotValue(['步骤一', '步骤二'])).toBe('步骤一\n步骤二')
  })

  it('对象序列化为 JSON', () => {
    expect(formatSnapshotValue({ username: 'tester' })).toBe('{\n  "username": "tester"\n}')
  })

  it('普通值转为字符串', () => {
    expect(formatSnapshotValue(2)).toBe('2')
    expect(formatSnapshotValue('文本')).toBe('文本')
  })
})

describe('diffSnapshots', () => {
  it('内容一致时所有行都标记为未变化', () => {
    const rows = diffSnapshots({ title: '登录', steps: ['a'] }, { title: '登录', steps: ['a'] })
    expect(rows.some((row) => row.changed)).toBe(false)
  })

  it('单字段修改只标记该字段', () => {
    const rows = diffSnapshots({ title: '旧标题', expected_result: '成功' }, { title: '新标题', expected_result: '成功' })
    const changed = rows.filter((row) => row.changed)
    expect(changed).toHaveLength(1)
    expect(changed[0].field).toBe('title')
    expect(changed[0].before).toBe('旧标题')
    expect(changed[0].after).toBe('新标题')
  })

  it('数组字段按整体文本比较', () => {
    const rows = diffSnapshots({ steps: ['打开页面', '点击登录'] }, { steps: ['打开页面', '点击提交'] })
    const steps = rows.find((row) => row.field === 'steps')
    expect(steps?.changed).toBe(true)
    expect(steps?.before).toBe('打开页面\n点击登录')
  })

  it('字段缺失视为空字符串参与比较', () => {
    const rows = diffSnapshots({ title: '登录' }, { title: '登录', module: '认证' })
    const moduleRow = rows.find((row) => row.field === 'module')
    expect(moduleRow?.changed).toBe(true)
    expect(moduleRow?.before).toBe('')
    expect(moduleRow?.after).toBe('认证')
  })

  it('多字段变更按固定字段顺序返回', () => {
    const rows = diffSnapshots(
      { title: '旧', priority: 'P2', expected_result: '旧结果' },
      { title: '新', priority: 'P0', expected_result: '新结果' }
    )
    const changedFields = rows.filter((row) => row.changed).map((row) => row.field)
    expect(changedFields).toEqual(['title', 'priority', 'expected_result'])
  })
})
