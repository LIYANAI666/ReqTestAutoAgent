export interface Requirement {
  id: number
  req_id: string
  title: string
  description: string
  prd_content: string
  status: string
  created_at: string
  updated_at: string
}

export interface TestCase {
  id: number
  test_id: string
  project_id?: string
  title: string
  module: string
  description: string
  test_type: string
  test_method: string
  priority: string
  status: string
  preconditions: string
  test_steps: string
  test_data: string
  expected_result: string
  actual_result: string
  requirement_id: number | null
  version: number
  user_id?: string
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export interface TestSuite {
  id: number
  name: string
  description: string
  status: string
  created_at: string
  updated_at: string
}

export interface TestRun {
  id: number
  name: string
  description: string
  suite_id: number | null
  status: string
  total_cases: number
  passed_count: number
  failed_count: number
  skipped_count: number
  started_at: string | null
  completed_at: string | null
  created_at: string
}

export interface TestExecution {
  id: number
  run_id: number
  case_id: number
  case_title: string
  status: string
  error_message: string
  execution_time: number
  started_at: string
  completed_at: string
}

export interface Stats {
  total_cases: number
  draft_cases: number
  pending_cases: number
  total_suites: number
  total_runs: number
  passed_runs: number
  failed_runs: number
}

export interface PageResponse<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export type TestCaseType = 
  | 'UI测试' 
  | '接口测试' 
  | '单元测试' 
  | '集成测试' 
  | '系统测试'
  | '端到端测试'
  | '回归测试'
  | '性能测试'
  | '安全测试'
  | '兼容性测试'
  | '冒烟测试'
  | '可用性测试'
  | '探索性测试'

export type Priority = 'P0' | 'P1' | 'P2' | 'P3'

export type Status = '草稿' | '待审核' | '已通过' | '待执行' | '执行中' | '已完成'