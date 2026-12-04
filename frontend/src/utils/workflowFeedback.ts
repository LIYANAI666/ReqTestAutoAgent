/**
 * 工作流结果反馈：把后端结构化错误与质量指标转成用户看得懂的弹窗。
 *
 * 两类提示：
 *  1. 任务失败（showTaskFailure）——按 error_code 给出针对性指引，
 *     如余额不足要引导去充值/换模型，而不是把原始 402 文本糊在脸上；
 *  2. 生成质量不优（showQualityWarning）——用例虽然生成了，但一致性/逻辑
 *     有缺陷，提示用户去核对，避免把「能跑通」误当成「结果可信」。
 */
import { ElMessageBox } from 'element-plus'
import type { GraphStatus, ValidationReport } from '@/api/workflowGraph'

export interface FeedbackAction {
  key: string
  label: string
  primary?: boolean
}

/** error_code → 展示用的标题/图标/按钮。后端已给 title/hint，这里补前端动作。 */
const ACTION_LABEL: Record<string, { label: string; route?: string }> = {
  recharge: { label: '去模型管理', route: '/models' },
  update_config: { label: '去模型管理', route: '/models' },
  check_config: { label: '去模型管理', route: '/models' },
  retry: { label: '知道了' },
  contact: { label: '知道了' },
}

const ERROR_TYPE: Record<string, 'error' | 'warning'> = {
  insufficient_balance: 'error',
  auth_failed: 'error',
  model_not_found: 'error',
  rate_limited: 'warning',
  timeout: 'warning',
  network: 'warning',
  invalid_mindmap: 'warning',
  empty_plan: 'warning',
  all_cases_invalid: 'warning',
  no_cases: 'warning',
}

export interface FailureFeedback {
  title: string
  message: string
  code: string
  actionKey: string
  actionLabel: string
  route?: string
}

/**
 * 把失败状态转成弹窗内容；非失败状态返回 null。
 * 后端未给出结构化错误时，退回 errors[0].reason 或兜底文案。
 */
export function buildFailureFeedback(
  data: GraphStatus,
  fallbackMessage = '生成失败，请稍后重试'
): FailureFeedback | null {
  if (data.status !== 'failed') return null

  const code = data.error_code || 'unknown'
  const rawReason = String(data.errors?.[0]?.reason || '')
  const actionKey = data.error_action || 'contact'
  const action = ACTION_LABEL[actionKey] || ACTION_LABEL.contact

  return {
    title: data.error_title || '任务失败',
    // 有 hint 用 hint（可操作指引），否则用原始原因，最后兜底
    message: data.error_hint || rawReason || fallbackMessage,
    code,
    actionKey,
    actionLabel: action.label,
    route: action.route,
  }
}

/**
 * 弹出失败提示。
 * 返回非 null 表示用户点了确认按钮（此时调用方可按 route 跳转）；
 * 关闭弹窗返回 null。
 */
export async function showTaskFailure(
  data: GraphStatus,
  fallbackMessage?: string
): Promise<FailureFeedback | null> {
  const feedback = buildFailureFeedback(data, fallbackMessage)
  if (!feedback) return null

  try {
    await ElMessageBox.alert(feedback.message, feedback.title, {
      type: ERROR_TYPE[feedback.code] || 'error',
      confirmButtonText: feedback.actionLabel,
      showClose: true,
      distinguishCancelAndClose: false,
    })
    return feedback
  } catch {
    // 用户关闭弹窗：不跳转、不报错
    return null
  }
}

export interface QualityIssue {
  label: string
  detail: string
}

/**
 * 从校验报告里提取「生成内容不优」的问题清单。
 * 只在确有缺陷时返回非空数组；全部达标返回空数组（调用方据此决定是否弹窗）。
 */
export function collectQualityIssues(validation?: ValidationReport): QualityIssue[] {
  if (!validation) return []
  const issues: QualityIssue[] = []

  const gate = validation.quality_gate
  if (gate && gate.passed === false && gate.failures?.length) {
    const text = gate.failures
      .map((f) => `${metricLabel(f.metric)} ${f.value}（要求${f.op === '>=' ? '≥' : '≤'} ${f.limit}）`)
      .join('；')
    issues.push({ label: '一致性未达标', detail: text })
  }

  const fidelity = validation.fidelity
  if (fidelity) {
    if (typeof fidelity.ungrounded_ratio === 'number' && fidelity.ungrounded_ratio > 0.15) {
      issues.push({
        label: '参数与原文不符',
        detail: `${Math.round(fidelity.ungrounded_ratio * 100)}% 的用例含原文未出现的参数`,
      })
    }
    const fabricated = fidelity.fabricated_entity_cases?.length || 0
    if (fabricated > 0) {
      issues.push({ label: '疑似虚构实体', detail: `${fabricated} 条用例引入了原文没有的实体` })
    }
  }

  const logic = validation.logic
  const conflictCount = logic?.conflict_count || 0
  if (conflictCount > 0) {
    issues.push({
      label: '逻辑反转',
      detail: `${conflictCount} 条用例的断言与需求极性相反`,
    })
  }
  const criticCount = logic?.critic?.reversal_count || 0
  if (criticCount > 0) {
    issues.push({ label: '疑似语义读反', detail: `AI 复核另发现 ${criticCount} 条疑似反转，建议人工确认` })
  }

  const invalid = validation.invalid || 0
  if (invalid > 0) {
    issues.push({ label: '无效用例', detail: `${invalid} 条未通过结构校验，已不落库` })
  }

  return issues
}

/** 质量不优时弹提示；返回 true 表示用户点了「去用例库查看」，false 表示无问题或已关闭。 */
export async function showQualityWarning(validation?: ValidationReport): Promise<boolean> {
  const issues = collectQualityIssues(validation)
  if (!issues.length) return false

  const html = issues
    .map((i) => `<li style="margin-bottom:6px"><b>${i.label}</b>：${i.detail}</li>`)
    .join('')
  try {
    await ElMessageBox.alert(
      `<div>用例已生成，但检测到以下质量问题，建议到用例库逐条核对：</div>
       <ul style="margin:8px 0 0;padding-left:18px">${html}</ul>`,
      '生成质量提示',
      {
        type: 'warning',
        dangerouslyUseHTMLString: true,
        confirmButtonText: '去用例库查看',
        showClose: true,
      }
    )
    return true
  } catch {
    // 关闭弹窗：不跳转
    return false
  }
}

function metricLabel(metric: string): string {
  const labels: Record<string, string> = {
    anchor_ratio: '锚点覆盖',
    ungrounded_ratio: '未锚定参数占比',
    fabricated_ratio: '虚构实体占比',
    logic_conflict_ratio: '逻辑冲突占比',
  }
  return labels[metric] || metric
}
