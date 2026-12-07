/**
 * 线性测试用例生成工作流 API 客户端
 * 流程：上传(原型图/需求文档) → 思维导图(主/子功能) → 生成测试用例(表格，增删改查)
 */
import { get, post, put, del } from '@/utils/http'

const BASE = '/workflow'

export interface WorkflowTestCase {
  id?: number
  case_no: string
  main_function: string
  sub_function: string
  priority: string
  title: string
  preconditions: string
  steps: string[]
  expected_result: string
  test_result: string
}

export interface WorkflowResponse {
  success: boolean
  message: string
  analysis_id?: string
  data?: any
  total?: number
}

/** 需求分析记录（左侧列表项） */
export interface AnalysisRecord {
  analysis_id: string
  source_name: string
  source_type: string
  summary: string
  status: string
  project_id?: string | null
  version_id?: string | null
  version_name?: string | null
  test_point_count: number
  has_mindmap: boolean
  needs_sync?: boolean
  testcase_count: number
  created_at: string | null
  updated_at: string | null
}

/** 思维导图节点 */
export interface MindMapNode {
  node_id: string
  parent_id?: string | null
  level?: number
  order?: number
  label: string
  node_type: string
  priority?: string
  description?: string
  children?: MindMapNode[]
}

export interface AnalysisMindMap {
  map_id: string
  analysis_id: string
  title?: string
  root_node: MindMapNode
  total_nodes?: number
}

export interface AnalysisDetail {
  analysis: {
    analysis_id: string
    source_name: string
    source_type: string
    summary: string
    status: string
    project_id?: string | null
    version_id?: string | null
    requirement_id?: string | null
    test_points: unknown[]
    requirement_analysis?: Record<string, unknown>
    created_at: string | null
    updated_at: string | null
  }
  mind_map: AnalysisMindMap | null
  mindmap_title: string | null
  mindmap_needs_sync?: boolean
  mindmap_sync_reason?: string | null
  testcase_count: number
}

/** 一致性影响报告：上游改动传播到下游的结果 */
export interface ImpactReport {
  renamed?: Array<{ level: string; from: string; to: string; parent_label?: string; cases?: number }>
  orphaned_cases?: number
  uncovered_nodes?: string[]
  affected_cases?: number
  removed_nodes?: number
  added_nodes?: number
  mindmap_needs_sync?: boolean
  reason?: string
}

export interface AnalysisListResponse {
  success: boolean
  total: number
  data: { items: AnalysisRecord[] }
}

/** 后端持久化的思维导图节点（snake_case，与 workflow_service 对齐） */
export interface MindMapBackendNode {
  node_id?: string
  label: string
  node_type: string
  priority?: string
  description?: string | null
  children?: MindMapBackendNode[]
}

/** 后端持久化的思维导图数据 */
export interface MindMapData {
  map_id?: string
  analysis_id?: string
  title?: string
  root_node: MindMapBackendNode
  total_nodes?: number
  version_id?: string
  version_no?: number
}

export interface MindMapVersionItem {
  version_id: string
  version_no: number
  change_summary: string | null
  is_confirmed: boolean
  created_at: string | null
}

export interface MindMapVersionListResponse {
  success: boolean
  total: number
  data: { items: MindMapVersionItem[] }
}

export interface MindMapVersionDetail {
  version_id: string
  version_no: number
  structure: MindMapData | null
  map_data: MindMapData | null
  change_summary: string | null
  created_at: string | null
}

export interface MindMapVersionDetailResponse {
  success: boolean
  data: { version: MindMapVersionDetail }
}

export interface AnalysisDetailResponse {
  success: boolean
  data: AnalysisDetail
}

export const workflowApi = {
  /** 列出当前用户的需求分析记录（可按项目/版本过滤） */
  listAnalyses(
    limit = 20,
    filters?: { projectId?: string; versionId?: string }
  ): Promise<AnalysisListResponse> {
    return get(`${BASE}/analyses`, {
      params: {
        limit,
        project_id: filters?.projectId || undefined,
        version_id: filters?.versionId || undefined
      }
    })
  },

  /** 按「项目 + 版本」汇总该版本资料并生成需求分析 */
  generateAnalysis(projectId: string, versionId: string): Promise<WorkflowResponse> {
    return post(`${BASE}/analyses/generate`, { project_id: projectId, version_id: versionId }, {
      // 汇总文档与原型图后调用模型，耗时较长
      timeout: 300000
    })
  },

  /** 人工编辑分析成果（摘要 / 测试点 / 结构化事实） */
  updateAnalysis(
    analysisId: string,
    payload: {
      summary?: string
      test_points?: unknown[]
      requirement_analysis?: Record<string, unknown>
    }
  ): Promise<WorkflowResponse> {
    return put(`${BASE}/analyses/${analysisId}`, payload)
  },

  /** 按当前分析成果重建脑图，并把结构变更传播到测试用例 */
  syncAnalysis(analysisId: string): Promise<WorkflowResponse> {
    return post(`${BASE}/analyses/${analysisId}/sync`, {}, { timeout: 180000 })
  },

  /** 获取单条需求分析详情 */
  getAnalysis(analysisId: string): Promise<AnalysisDetailResponse> {
    return get(`${BASE}/analyses/${analysisId}`)
  },

  /** 上传 UI 原型图或需求文档，梳理测试点并生成思维导图 */
  upload(
    file: File,
    onProgress?: (percent: number) => void,
    options?: { projectId?: string; requirementId?: string; versionId?: string }
  ): Promise<WorkflowResponse> {
    const formData = new FormData()
    formData.append('file', file)
    if (options?.projectId) formData.append('project_id', options.projectId)
    if (options?.requirementId) formData.append('requirement_id', options.requirementId)
    if (options?.versionId) formData.append('version_id', options.versionId)
    return post(`${BASE}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      // 需求解析与思维导图生成依赖 LLM，耗时较长
      timeout: 180000,
      onUploadProgress: (event) => {
        if (!onProgress || !event.total) return
        onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)))
      }
    })
  },

  /** 文本需求分析 */
  analyzeText(
    text: string,
    options?: { projectId?: string; requirementId?: string }
  ): Promise<WorkflowResponse> {
    const params = new URLSearchParams({ text })
    if (options?.projectId) params.append('project_id', options.projectId)
    if (options?.requirementId) params.append('requirement_id', options.requirementId)
    return post(`${BASE}/upload`, params, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    })
  },

  /** 重新生成思维导图 */
  buildMindmap(analysisId: string): Promise<WorkflowResponse> {
    return post(`${BASE}/mindmap/build`, { analysis_id: analysisId, map_data: {} })
  },

  /** 保存思维导图（完整 map_data） */
  /** 保存思维导图（同时生成一个不可变版本快照） */
  saveMindmap(
    analysisId: string,
    mapData: MindMapData,
    structure?: Record<string, unknown> | null,
    changeSummary?: string
  ): Promise<WorkflowResponse> {
    return put(`${BASE}/mindmap`, {
      analysis_id: analysisId,
      map_data: mapData,
      structure: structure ?? null,
      change_summary: changeSummary
    })
  },

  /** 获取思维导图 */
  getMindmap(analysisId: string): Promise<WorkflowResponse> {
    return get(`${BASE}/mindmap`, { params: { analysis_id: analysisId } })
  },

  /** 思维导图版本列表（仅元数据） */
  listMindmapVersions(analysisId: string): Promise<MindMapVersionListResponse> {
    return get(`${BASE}/mindmap/versions`, { params: { analysis_id: analysisId } })
  },

  /** 获取指定版本快照 */
  getMindmapVersion(versionId: string): Promise<MindMapVersionDetailResponse> {
    return get(`${BASE}/mindmap/versions/${versionId}`)
  },

  /** 生成测试用例（数量由 Agent 判断） */
  generateTestcases(analysisId: string): Promise<WorkflowResponse> {
    return post(`${BASE}/testcases/generate`, { analysis_id: analysisId, map_data: {} })
  },

  /** 查询测试用例列表 */
  listTestcases(analysisId: string): Promise<WorkflowResponse> {
    return get(`${BASE}/testcases`, { params: { analysis_id: analysisId } })
  },

  /** 新增测试用例 */
  createTestcase(analysisId: string, data: Partial<WorkflowTestCase>): Promise<WorkflowResponse> {
    return post(`${BASE}/testcases`, data, { params: { analysis_id: analysisId } })
  },

  /** 编辑测试用例 */
  updateTestcase(caseId: number, data: Partial<WorkflowTestCase>): Promise<WorkflowResponse> {
    return put(`${BASE}/testcases/${caseId}`, data)
  },

  /** 删除测试用例 */
  deleteTestcase(caseId: number): Promise<WorkflowResponse> {
    return del(`${BASE}/testcases/${caseId}`)
  }
}