/**
 * 脑图业务模型与渲染模型的基础类型。
 *
 * 原则：业务模型（BusinessNode）是后端持久化与追溯的唯一规范；
 * 渲染模型（RenderNode）是 simple-mind-map 的数据格式，只在前端适配层出现。
 */

export type MindMapNodeType =
  | 'root'
  | 'main_function'
  | 'sub_function'
  | 'test_point'
  | 'test_scenario'

/** 规范化业务节点（稳定 node_id 由后端或适配层保证稳定） */
export interface BusinessNode {
  node_id: string
  text: string
  node_type: MindMapNodeType
  children: BusinessNode[]
}

/** simple-mind-map 的节点数据（结构宽松，避免耦合库内部细节） */
export interface RenderNode {
  data: Record<string, any>
  children?: RenderNode[]
  [key: string]: any
}

export const NODE_TYPE_LABELS: Record<MindMapNodeType, string> = {
  root: '根节点',
  main_function: '主功能',
  sub_function: '子功能',
  test_point: '测试点',
  test_scenario: '测试场景'
}
