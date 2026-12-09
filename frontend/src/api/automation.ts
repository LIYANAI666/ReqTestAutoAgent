/**
 * 自动化用例 API
 *
 * 注意：这一层不做「生成脚本」。后端产出的是结构化自动化用例
 * （动作 / 目标 / 定位器 / 输入 / 断言），定位器由测试同学补齐。
 */
import { get, post, put, del } from '@/utils/http'

export type AutomationLevel = 'high' | 'medium' | 'low' | 'unsuitable'
export type AutomationStatus = 'draft' | 'ready' | 'disabled'

export interface AutomationDimension {
  stability: number
  repeatability: number
  frequency: number
  assertability: number
}

export interface AutomationReason {
  type: 'plus' | 'minus'
  code: string
  text: string
  points: number
}

export interface AutomationBlocker {
  code: string
  text: string
}

export interface AutomationCandidate {
  test_id: string
  id: number
  title: string
  priority: string
  test_type: string
  main_function?: string | null
  sub_function?: string | null
  expected_result?: string | null
  needs_update: boolean
  exec_count: number
  suite_count: number
  source_hash: string
  converted: { auto_id: string; status: AutomationStatus; needs_update: boolean } | null
  score: number
  level: AutomationLevel
  blockers: AutomationBlocker[]
  reasons: AutomationReason[]
  dimensions: AutomationDimension
  step_count: number
}

export interface AutomationAssessmentSummary {
  total: number
  high: number
  medium: number
  low: number
  unsuitable: number
  converted: number
}

export interface AutomationStep {
  step_number: number
  action: string
  target: string
  selector: string
  value: string
  assertion: string
  source_step?: string
}

export interface AutomationCase {
  id: number
  auto_id: string
  source_test_id: string
  source_case_version: number
  source_hash: string
  project_id: string | null
  version_id: string | null
  title: string
  framework: string
  status: AutomationStatus
  fitness_score: number
  fitness_level: AutomationLevel
  fitness_reasons: AutomationReason[]
  preconditions: string[]
  variables: Record<string, unknown>
  steps: AutomationStep[]
  assertions: string[]
  needs_locator: number
  notes: string | null
  needs_update: boolean
  update_reason: string | null
  created_at: string | null
  updated_at: string | null
}

export interface ConvertResult {
  created: AutomationCase[]
  updated: AutomationCase[]
  skipped: Array<{ test_id: string; reason: string }>
  total: number
}

export interface AutomationSummary {
  assessment: AutomationAssessmentSummary
  automation: {
    total: number
    draft: number
    ready: number
    disabled: number
    needs_locator: number
    needs_update: number
  }
}

export const automationApi = {
  candidates(params: {
    project_id?: string
    version_id?: string
    keyword?: string
    min_level?: AutomationLevel
    include_unsuitable?: boolean
  }): Promise<{ items: AutomationCandidate[]; summary: AutomationAssessmentSummary }> {
    return get('/automation/candidates', { params })
  },

  summary(params: { project_id?: string; version_id?: string }): Promise<AutomationSummary> {
    return get('/automation/summary', { params })
  },

  convert(payload: {
    test_ids: string[]
    framework?: string
    allow_low?: boolean
    overwrite?: boolean
  }): Promise<ConvertResult> {
    return post('/automation/convert', payload)
  },

  checkDrift(): Promise<{ checked: number; drifted: Array<{ auto_id: string; source_test_id: string; reason: string }> }> {
    return post('/automation/check-drift')
  },

  list(params: { project_id?: string; version_id?: string; status?: AutomationStatus }): Promise<{ items: AutomationCase[]; total: number }> {
    return get('/automation', { params })
  },

  get(autoId: string): Promise<AutomationCase> {
    return get(`/automation/${autoId}`)
  },

  update(
    autoId: string,
    payload: Partial<Pick<AutomationCase, 'title' | 'status' | 'framework' | 'notes' | 'variables' | 'steps'>>
  ): Promise<AutomationCase> {
    return put(`/automation/${autoId}`, payload)
  },

  remove(autoId: string): Promise<{ success: boolean; auto_id: string; source_test_id: string }> {
    return del(`/automation/${autoId}`)
  },

  sync(autoId: string): Promise<{ automation: AutomationCase; restored_selectors: number }> {
    return post(`/automation/${autoId}/sync`)
  }
}
