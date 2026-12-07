import { get, post, put, del } from '@/utils/http'

/** 模型提供商目录项（catalog 仅表示可配置，不代表已连接） */
export interface ProviderCatalogItem {
  provider: string
  name: string
  base_url: string
  default_model: string
  status: 'available' | 'planned'
  /** 自定义/其他模型：Base URL 与模型名由用户自行填写 */
  is_custom?: boolean
}

/** 配置状态：以「真实连通性测试结果」为准，不以「有没有填 Key」为准 */
export type ProviderConfigState = 'incomplete' | 'unverified' | 'verified' | 'failed'

/** 已保存的模型配置（后端不返回明文密钥） */
export interface ProviderConfig {
  config_id: string
  name: string
  provider: string
  base_url: string
  model_name: string
  has_api_key: boolean
  key_mask: string | null
  is_enabled: boolean
  is_default: boolean
  last_test_status: 'untested' | 'success' | 'failed'
  last_test_message: string | null
  last_test_latency_ms: number | null
  last_tested_at: string | null
  /** 尚未配置 / 未验证 / 已验证 / 验证失败 */
  config_state: ProviderConfigState
  /** 已验证且启用，才会被真正用于 AI 生成 */
  is_usable: boolean
  /** 还缺哪些必填项：base_url / model_name / api_key */
  missing_fields: string[]
  created_at: string | null
  updated_at: string | null
}

export interface ProviderPayload {
  name: string
  provider: string
  base_url: string
  model_name: string
  api_key?: string
  is_enabled: boolean
  is_default: boolean
}

export interface ProviderTestResult {
  status: 'success' | 'failed'
  message: string
  latency_ms: number | null
  tested_at: string
}

/** 任务类型 -> 模型名映射（空字符串/缺省表示不覆盖） */
export interface TaskModelMap {
  [task: string]: string
}

export interface TaskModelsData {
  task_models: TaskModelMap
  effective: TaskModelMap
  allowed_tasks: string[]
}

export const llmApi = {
  catalog(): Promise<{ success: boolean; data: { providers: ProviderCatalogItem[] } }> {
    return get('/llm/providers/catalog')
  },

  list(): Promise<{ success: boolean; total: number; data: { items: ProviderConfig[] } }> {
    return get('/llm/providers')
  },

  create(payload: ProviderPayload): Promise<{ success: boolean; data: { config: ProviderConfig } }> {
    return post('/llm/providers', payload)
  },

  update(
    configId: string,
    payload: Partial<ProviderPayload>
  ): Promise<{ success: boolean; data: { config: ProviderConfig } }> {
    return put(`/llm/providers/${configId}`, payload)
  },

  remove(configId: string): Promise<{ success: boolean }> {
    return del(`/llm/providers/${configId}`)
  },

  test(configId: string): Promise<{ success: boolean; data: ProviderTestResult }> {
    return post('/llm/providers/test', { config_id: configId }, { timeout: 60000 })
  },

  getTaskModels(): Promise<{ success: boolean; data: TaskModelsData }> {
    return get('/llm/task-models')
  },

  saveTaskModels(
    taskModels: TaskModelMap
  ): Promise<{ success: boolean; data: { task_models: TaskModelMap } }> {
    return put('/llm/task-models', { task_models: taskModels })
  }
}
