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
  case_no?: string | null
  analysis_id?: string | null
  main_function?: string | null
  sub_function?: string | null
  test_point_id?: string | null
  mindmap_version_id?: string | null
  generation_task_id?: string | null
  test_result?: string | null
  /** 归属项目版本（迭代） */
  version_id?: string | null
  /** 上游变更后待复核 */
  needs_update?: boolean
  update_reason?: string | null
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export interface TestCaseVersion {
  id: number
  test_id: string
  user_id: string
  version: number
  action: string
  changed_by?: string | null
  changed_at?: string | null
  /** 仅在查询单个版本时返回完整快照 */
  snapshot?: Record<string, unknown>
}

export interface TestSuite {
  suite_id: string
  name: string
  description: string
  project_id?: string | null
  user_id?: string
  created_at: string
  updated_at?: string | null
}

export interface TestRun {
  run_id: string
  suite_id: string
  project_id?: string | null
  version_id?: string | null
  user_id?: string
  environment?: string | null
  executor?: string | null
  status: string
  total_cases: number
  passed_count: number
  failed_count: number
  blocked_count?: number
  start_time?: string | null
  end_time?: string | null
  duration?: number | null
  created_at?: string | null
}

export interface TestExecution {
  execution_id: string
  test_id: string
  run_id: string
  status: string
  actual_result?: string | null
  error_message?: string | null
  execution_time?: number | null
  executor?: string | null
  executed_at?: string | null
}

export interface TestRunDetail extends TestRun {
  executions: TestExecution[]
}

/** JUnit XML 导入结果摘要 */
export interface JunitImportResult {
  run_id: string
  total: number
  matched: number
  unmatched: number
  created: number
  updated: number
  passed: number
  failed: number
  blocked: number
  unmatched_cases: Array<{ name: string; classname: string; status: string }>
  run: TestRun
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