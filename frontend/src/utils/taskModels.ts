/** 任务模型选择相关的纯函数，便于单测 */

export const TASK_KEYS = ['analysis', 'generation', 'vision'] as const

export type TaskKey = (typeof TASK_KEYS)[number]

/** 从已保存配置中收集模型名候选：去空、去重、保持出现顺序 */
export function collectModelOptions(
  configs: Array<{ model_name?: string | null }>
): string[] {
  const seen = new Set<string>()
  for (const config of configs) {
    const model = (config.model_name || '').trim()
    if (model) seen.add(model)
  }
  return Array.from(seen)
}

/** 构造提交给后端的映射：仅保留白名单任务，空值保留以表示清除 */
export function buildTaskPayload(
  tasks: Record<string, string | undefined>,
  keys: readonly string[] = TASK_KEYS
): Record<string, string> {
  const payload: Record<string, string> = {}
  for (const key of keys) {
    payload[key] = (tasks[key] || '').trim()
  }
  return payload
}
