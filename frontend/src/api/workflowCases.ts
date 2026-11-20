/**
 * 工作流测试用例 CRUD API 客户端（P4）
 */
import { del, get, patch, post } from '@/utils/http'

const BASE = '/workflow/cases'

export interface WorkflowCase {
  id: number
  case_no: string
  analysis_id: string
  main_function: string
  sub_function: string
  priority: string
  title: string
  preconditions: string
  steps: string[]
  expected_result: string
  test_result: string
  test_point_id: string
  mindmap_version_id: string
  generation_task_id: string
  needs_review: boolean
  is_deleted: boolean
  deleted_at: string | null
}

export interface CaseListParams {
  analysis_id?: string
  keyword?: string
  priority?: string
  test_point_id?: string
  needs_review?: boolean
  include_deleted?: boolean
  page?: number
  page_size?: number
}

export interface CaseListResult {
  total: number
  page: number
  page_size: number
  items: WorkflowCase[]
}

export function listWorkflowCases(params: CaseListParams) {
  return get<CaseListResult>(BASE, { params })
}

export function updateWorkflowCase(id: number, payload: Partial<WorkflowCase>) {
  return patch<WorkflowCase>(`${BASE}/${id}`, payload)
}

export function deleteWorkflowCase(id: number) {
  return del<{ id: number; is_deleted: boolean }>(`${BASE}/${id}`)
}

export function batchDeleteWorkflowCases(ids: number[]) {
  return post<{ requested: number; deleted: number }>(`${BASE}/batch-delete`, { ids })
}
