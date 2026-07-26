import { get, post, put, del } from '@/utils/http'

export interface ProjectInfo {
  id: number
  project_id: string
  name: string
  description: string | null
  user_id: string
  status: string
  created_at: string | null
  updated_at: string | null
}

export interface ProjectListResponse {
  total: number
  items: ProjectInfo[]
}

export interface ProjectCreateRequest {
  name: string
  description?: string
  project_id?: string
}

export const projectApi = {
  /** 获取当前用户的所有项目 */
  getList(): Promise<ProjectListResponse> {
    return get('/projects')
  },

  /** 创建新项目 */
  create(data: ProjectCreateRequest): Promise<ProjectInfo> {
    return post('/projects', data)
  },

  /** 获取项目详情 */
  getById(projectId: string): Promise<ProjectInfo> {
    return get(`/projects/${projectId}`)
  },

  /** 更新项目 */
  update(projectId: string, data: Partial<ProjectCreateRequest>): Promise<ProjectInfo> {
    return put(`/projects/${projectId}`, data)
  },

  /** 删除项目 */
  delete(projectId: string): Promise<void> {
    return del(`/projects/${projectId}`)
  }
}