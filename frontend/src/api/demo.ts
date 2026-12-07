/**
 * 演示模式接口
 * 后端返回一份预置数据集（只读）：需求原文 → 解析结果 → 脑图 → 用例。
 */
import { get } from '@/utils/http'

export type DemoNodeType = 'root' | 'main_function' | 'sub_function' | 'test_point' | 'test_scenario'

export interface DemoNode {
  node_id: string
  text: string
  node_type: DemoNodeType
  children: DemoNode[]
}

export interface DemoRule {
  id: string
  modal: string
  text: string
}

export interface DemoRisk {
  level: 'high' | 'medium' | 'low'
  title: string
  detail: string
}

export interface DemoCase {
  case_no: string
  title: string
  priority: string
  test_type: string
  module: string
  main_function: string
  sub_function: string
  test_point_id: string
  preconditions: string[]
  steps: string[]
  expected_result: string
  tags: string[]
}

export interface DemoCounts {
  main_functions: number
  sub_functions: number
  test_points: number
  rule_clauses: number
  cases: number
  risks: number
}

export interface DemoDataset {
  dataset_id: string
  project: { name: string; description: string }
  requirement: { title: string; source: string; text: string }
  analysis: {
    summary: string
    counts: DemoCounts
    rule_clauses: DemoRule[]
    risks: DemoRisk[]
  }
  mindmap: DemoNode
  cases: DemoCase[]
  case_stats: Record<string, number>
}

export function fetchDemoDataset(): Promise<DemoDataset> {
  return get<{ success: boolean; data: DemoDataset }>('/demo/dataset').then((res) => res.data)
}
