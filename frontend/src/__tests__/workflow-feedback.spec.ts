import { describe, expect, it } from 'vitest'
import { buildFailureFeedback, collectQualityIssues } from '@/utils/workflowFeedback'
import type { GraphStatus, ValidationReport } from '@/api/workflowGraph'

function status(partial: Partial<GraphStatus>): GraphStatus {
  return {
    task_id: 'T-1',
    stage: 'parsing',
    status: 'failed',
    interrupt: null,
    errors: [],
    metrics: [],
    ...partial
  }
}

describe('buildFailureFeedback', () => {
  it('非失败状态返回 null', () => {
    expect(buildFailureFeedback(status({ status: 'completed' }))).toBeNull()
  })

  it('余额不足给出可操作指引与「去模型管理」', () => {
    const fb = buildFailureFeedback(
      status({
        error_code: 'insufficient_balance',
        error_title: '模型账户余额不足',
        error_hint: '请前往服务商控制台充值，或切换其他可用模型配置。',
        error_action: 'recharge'
      })
    )
    expect(fb).not.toBeNull()
    expect(fb!.title).toBe('模型账户余额不足')
    expect(fb!.message).toContain('充值')
    expect(fb!.actionLabel).toBe('去模型管理')
    expect(fb!.route).toBe('/models')
  })

  it('无结构化错误时退回原始 reason', () => {
    const fb = buildFailureFeedback(
      status({ errors: [{ node: 'parse_sources', reason: '上游返回 500' }] }),
      '生成失败'
    )
    expect(fb!.message).toBe('上游返回 500')
    expect(fb!.actionKey).toBe('contact')
  })

  it('既无 hint 也无 reason 时用兜底文案', () => {
    const fb = buildFailureFeedback(status({}), '生成失败，请稍后重试')
    expect(fb!.message).toBe('生成失败，请稍后重试')
  })
})

describe('collectQualityIssues', () => {
  it('无 validation 时返回空', () => {
    expect(collectQualityIssues(undefined)).toEqual([])
  })

  it('全部达标时返回空', () => {
    const validation: ValidationReport = {
      total: 10,
      valid: 10,
      invalid: 0,
      coverage_ratio: 1,
      duplicate_ratio: 0,
      missing_test_points: [],
      fidelity: { anchor_ratio: 1, ungrounded_ratio: 0, fabricated_entity_cases: [] },
      logic: { conflict_count: 0, conflict_ratio: 0, conflicts: [], by_kind: {} },
      quality_gate: { passed: true, failures: [], limits: {} }
    }
    expect(collectQualityIssues(validation)).toEqual([])
  })

  it('闸门未通过 / 参数不符 / 虚构实体 / 逻辑反转 / 复核反转 / 无效用例 均被列出', () => {
    const validation: ValidationReport = {
      total: 10,
      valid: 7,
      invalid: 3,
      coverage_ratio: 0.6,
      duplicate_ratio: 0,
      missing_test_points: [],
      fidelity: { ungrounded_ratio: 0.3, fabricated_entity_cases: [{}, {}] },
      logic: {
        conflict_count: 2,
        conflict_ratio: 0.2,
        conflicts: [],
        by_kind: { polarity: 2 },
        critic: { enabled: true, checked: 10, reversal_count: 1, findings: [] }
      },
      quality_gate: {
        passed: false,
        failures: [{ metric: 'anchor_ratio', value: 0.4, limit: 0.5, op: '>=' }],
        limits: {}
      }
    }
    const labels = collectQualityIssues(validation).map((i) => i.label)
    expect(labels).toContain('一致性未达标')
    expect(labels).toContain('参数与原文不符')
    expect(labels).toContain('疑似虚构实体')
    expect(labels).toContain('逻辑反转')
    expect(labels).toContain('疑似语义读反')
    expect(labels).toContain('无效用例')
  })
})
