/**
 * 历史缺陷关联 API 客户端
 *
 * 只暴露「需求 → 历史 BUG 关联」所需的最小能力：
 * - correlateBugs：按需求（或需求分析记录）关联历史 BUG，产出异常测试场景与风险提示
 * - listBugs：按需求拉取已入库 BUG，供人工挑选作为关联输入
 *
 * 缺陷的增删改属缺陷管理系统职责，本平台不提供入口。
 */
import { get, post } from '@/utils/http'

const BASE = '/bugs'

export interface ApiEnvelope<T> {
  success: boolean
  message: string
  data?: T
}

export interface BugBrief {
  bug_id: string
  title: string
  severity: string
}

export interface SimilarBug {
  bug: BugBrief
  similarity_score: number
  similarity_reasons: string[]
  lessons_learned?: string
}

/** 关联产出的异常测试场景，字段与后端 TestCase 领域模型一致 */
export interface ExceptionTestCase {
  case_id?: string
  title: string
  priority?: string
  test_method?: string
  preconditions?: string
  steps?: string[]
  expected_result?: string
}

export interface RiskAssessment {
  risk_level?: string
  risk_factors?: string[]
  recommendations?: string[]
}

export interface CorrelateResult {
  similar_bugs: SimilarBug[]
  bug_analysis?: Record<string, unknown>
  exception_test_cases: ExceptionTestCase[]
  risk_assessment?: RiskAssessment
}

export interface BugRecord {
  id: number
  bug_id: string
  title: string
  description?: string
  module?: string
  requirement_id?: string | null
  project_id?: string | null
  bug_type?: string
  severity: string
  status: string
  created_at?: string | null
}

export interface BugListPayload {
  items: BugRecord[]
  total: number
  page: number
  page_size: number
}

export function correlateBugs(payload: {
  requirement_id?: string
  analysis_id?: string
  historical_bug_ids?: string[]
}): Promise<ApiEnvelope<CorrelateResult>> {
  return post(`${BASE}/correlate`, { historical_bug_ids: [], ...payload })
}

export function listBugs(params: {
  requirement_id?: string
  project_id?: string
  page?: number
  page_size?: number
}): Promise<BugListPayload> {
  return get(`${BASE}/`, { params })
}
