/**
 * 业务树 <-> simple-mind-map 渲染树适配层。
 *
 * - 业务字段（node_id / node_type）写入渲染节点的 data 中，随 getData() 一起持久化。
 * - 反向转换时优先使用 node_id，其次使用库自带的稳定 uid，最后才用树路径派生，
 *   避免每次加载/保存都重新生成节点 ID。
 */
import type { BusinessNode, MindMapNodeType, RenderNode } from './types'

const LEVEL_TYPES: MindMapNodeType[] = [
  'root',
  'main_function',
  'sub_function',
  'test_point'
]

function normalizeType(value: unknown, depth: number): MindMapNodeType {
  if (typeof value === 'string' && LEVEL_TYPES.includes(value as MindMapNodeType)) {
    return value as MindMapNodeType
  }
  return LEVEL_TYPES[Math.min(depth, LEVEL_TYPES.length - 1)]
}

/** 业务树 -> 渲染树 */
export function businessToRender(node: BusinessNode): RenderNode {
  return {
    data: {
      text: node.text,
      node_id: node.node_id,
      node_type: node.node_type
    },
    children: node.children.map(businessToRender)
  }
}

/** 渲染树 -> 业务树 */
export function renderToBusiness(
  render: RenderNode | null,
  depth = 0,
  path = 'root'
): BusinessNode {
  const data = (render?.data ?? {}) as Record<string, any>
  const rawId =
    (typeof data.node_id === 'string' && data.node_id) ||
    (typeof data.uid === 'string' && data.uid) ||
    `node-${path}`
  const children = render?.children ?? []
  return {
    node_id: rawId,
    text: typeof data.text === 'string' ? data.text : '',
    node_type: normalizeType(data.node_type, depth),
    children: children.map((child, index) =>
      renderToBusiness(child, depth + 1, `${path}-${index}`)
    )
  }
}

/** 统计业务树节点总数（含根节点） */
export function countBusinessNodes(node: BusinessNode | null): number {
  if (!node) return 0
  return 1 + node.children.reduce((total, child) => total + countBusinessNodes(child), 0)
}

/** 按类型统计业务节点数量 */
export function countNodesByType(node: BusinessNode | null): Record<string, number> {
  const result: Record<string, number> = {}
  const walk = (current: BusinessNode | null) => {
    if (!current) return
    result[current.node_type] = (result[current.node_type] ?? 0) + 1
    current.children.forEach(walk)
  }
  walk(node)
  return result
}
