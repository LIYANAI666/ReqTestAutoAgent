/**
 * 深度需求分析 API 客户端
 * 提供三次迭代工作流的前后端通信接口
 */
import { get, post, put } from '@/utils/http'
import axios from 'axios'

const BASE = '/api/v1/deep-analysis'

export interface WorkflowResponse {
  success: boolean
  message: string
  analysis_id?: string
  iteration?: number
  status?: string
  data?: any
  next_steps?: string[]
}

export interface MindMapNode {
  node_id: string
  parent_id?: string
  label: string
  level: number
  order: number
  node_type: string
  priority: string
  test_method?: string
  description?: string
  risk_level: string
  related_need_id?: string
  tags: string[]
  is_modified: boolean
  is_deleted: boolean
  children: MindMapNode[]
}

export interface MindMap {
  map_id: string
  analysis_id: string
  title: string
  version: number
  iteration: number
  root_node: MindMapNode
  total_nodes: number
  created_at: string
  updated_at: string
}

export interface AnalyzedNeed {
  need_id: string
  description: string
  need_type: string
  priority: string
  related_modules: string[]
  risks: string[]
  acceptance_criteria: string[]
  dependencies: string[]
  test_points: string[]
}

export interface DeepAnalysisResult {
  analysis_id: string
  source_document: string
  document_summary: string
  explicit_needs: AnalyzedNeed[]
  implicit_needs: AnalyzedNeed[]
  boundary_conditions: AnalyzedNeed[]
  exception_scenarios: AnalyzedNeed[]
  non_functional_needs: AnalyzedNeed[]
  system_boundaries: string[]
  key_entities: string[]
  data_flows: string[]
  integration_points: string[]
  constraints: string[]
  assumptions: string[]
  quality_score: {
    completeness: number
    accuracy: number
    coverage: number
    overall: number
    details: any
  }
}

export interface TestCaseItem {
  test_id: string
  title: string
  test_method: string
  priority: string
  module?: string
  test_data?: any
  expected_result?: string
  preconditions?: string
  steps?: string[]
  related_test_point?: string
  source_node?: string
}

export interface TestMethod {
  name: string
  description: string
  applicable: string
  example: string
}

export const deepAnalysisApi = {
  /**
   * 上传PDF需求文档并启动工作流
   */
  uploadPDF(file: File): Promise<WorkflowResponse> {
    const formData = new FormData()
    formData.append('file', file)
    return axios.post(`${BASE}/upload-pdf`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
        'Authorization': `Bearer ${localStorage.getItem('token')}`
      }
    }).then(res => res.data)
  },

  /**
   * 直接输入需求文本进行分析
   */
  analyzeText(text: string, sourceName?: string): Promise<WorkflowResponse> {
    return post(`${BASE}/analyze-text`, { text, source_name: sourceName })
  },

  /**
   * 获取工作流状态
   */
  getStatus(analysisId: string): Promise<WorkflowResponse> {
    return get(`${BASE}/status/${analysisId}`)
  },

  /**
   * 编辑思维导图
   */
  editMindmap(analysisId: string, editedNodes: any[]): Promise<WorkflowResponse> {
    return put(`${BASE}/mindmap/edit`, {
      analysis_id: analysisId,
      edited_nodes: editedNodes
    })
  },

  /**
   * 重新生成测试用例
   */
  regenerateTestcases(analysisId: string, selectedMethods?: string[]): Promise<WorkflowResponse> {
    return post(`${BASE}/testcases/regenerate`, {
      analysis_id: analysisId,
      selected_methods: selectedMethods
    })
  },

  /**
   * 提交迭代反馈
   */
  submitFeedback(
    analysisId: string,
    feedback: string,
    rating: number,
    specificIssues: string[],
    desiredImprovements: string[]
  ): Promise<WorkflowResponse> {
    return post(`${BASE}/iterate`, {
      analysis_id: analysisId,
      feedback,
      rating,
      specific_issues: specificIssues,
      desired_improvements: desiredImprovements
    })
  },

  /**
   * 获取可用的测试方法列表
   */
  getTestMethods(): Promise<{ success: boolean; total: number; methods: Record<string, TestMethod> }> {
    return get(`${BASE}/test-methods`)
  }
}