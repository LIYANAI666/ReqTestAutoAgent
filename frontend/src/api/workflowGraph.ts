/**
 * LangGraph 人工审核工作流 API 客户端（P3/P4）
 */
import { get, post } from '@/utils/http'

const BASE = '/workflow/graph'

export interface WorkflowNode {
  node_id: string
  text: string
  node_type?: string
  children: WorkflowNode[]
}

export interface ReviewInterrupt {
  task_id: string
  analysis_id: string
  map_id: string
  total_nodes: number
  root_node: WorkflowNode
  message: string
}

export interface GateFailure {
  metric: string
  value: number
  limit: number
  op: string
}

export interface FidelityReport {
  anchor_ratio?: number
  ungrounded_ratio?: number
  fabricated_entity_cases?: unknown[]
  ungrounded_metrics?: string[]
  missing_anchors?: string[]
}

export interface LogicCriticFinding {
  case: string
  title?: string
  kind: string
  reason: string
  confidence: string
}

export interface LogicReport {
  conflict_count: number
  conflict_ratio: number
  conflicts: Array<Record<string, unknown>>
  by_kind: Record<string, number>
  critic?: {
    enabled: boolean
    checked: number
    reversal_count: number
    findings: LogicCriticFinding[]
    error?: string | null
    errors?: string[]
  }
}

export interface ValidationReport {
  total: number
  valid: number
  invalid: number
  coverage_ratio: number
  duplicate_ratio: number
  missing_test_points: string[]
  fidelity?: FidelityReport
  logic?: LogicReport
  quality_gate?: {
    passed: boolean
    failures: GateFailure[]
    limits: Record<string, number>
  }
}

export interface GraphStatus {
  task_id: string
  stage: string
  status: string
  analysis_id?: string
  map_id?: string
  mindmap_version_id?: string
  review_decision?: string
  /** 结构化错误摘要：前端据此弹针对性提示（余额不足/密钥失效等） */
  error_code?: string
  error_title?: string
  error_hint?: string
  error_action?: string
  error_retryable?: boolean | null
  plan_summary?: {
    total_test_points: number
    total_estimated_cases: number
    methods_summary: Record<string, number>
  }
  validation?: ValidationReport
  next_nodes?: string[]
  interrupt: ReviewInterrupt | null
  errors: Array<Record<string, unknown>>
  metrics: Array<Record<string, unknown>>
}

export function startGraphWorkflow(payload: { requirement_text?: string; file_path?: string }) {
  return post<GraphStatus>(`${BASE}/start`, payload)
}

export function getGraphWorkflow(taskId: string) {
  return get<GraphStatus>(`${BASE}/${taskId}`)
}

export function confirmGraphWorkflow(
  taskId: string,
  payload: { decision: 'confirm' | 'edit'; map_data?: unknown; comment?: string }
) {
  return post<GraphStatus>(`${BASE}/${taskId}/confirm`, payload)
}

export function cancelGraphWorkflow(taskId: string) {
  return post<GraphStatus>(`${BASE}/${taskId}/cancel`)
}
