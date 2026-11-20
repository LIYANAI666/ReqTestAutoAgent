/**
 * 系统级接口（健康检查）
 * 健康检查不在 /api/v1 前缀下，使用独立 axios 请求，避免与业务封装混用。
 */
import axios from 'axios'

export interface HealthResponse {
  status: string
  version: string
  database: string
  cache: string
  vector_store: string
  llm: string
  timestamp: string
}

export function getHealth(): Promise<HealthResponse> {
  return axios.get<HealthResponse>('/health', { timeout: 8000 }).then((res) => res.data)
}
