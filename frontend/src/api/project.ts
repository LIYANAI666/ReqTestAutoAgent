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

export interface ProjectUpdateRequest {
  name?: string
  description?: string
  status?: string
}

/** 项目聚合统计（后端 /projects/stats） */
export interface ProjectStatsItem {
  project_id: string
  name: string
  description: string | null
  status: string
  created_at: string | null
  updated_at: string | null
  requirement_count: number
  testcase_count: number
  last_activity_at: string | null
  stage: 'awaiting_requirement' | 'awaiting_cases' | 'cases_ready'
  /** 当前后端未按项目归档思维导图，恒为 null */
  mindmap_status: string | null
}

export interface ProjectStatsResponse {
  total: number
  items: ProjectStatsItem[]
}

export interface ProjectDeleteResponse {
  success: boolean
  project_id: string
  message: string
}

export const projectApi = {
  /** 获取当前用户的所有项目 */
  getList(): Promise<ProjectListResponse> {
    return get('/projects')
  },

  /** 获取项目聚合统计（需求数、用例数、当前阶段） */
  getStats(): Promise<ProjectStatsResponse> {
    return get('/projects/stats')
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
  update(projectId: string, data: ProjectUpdateRequest): Promise<ProjectInfo> {
    return put(`/projects/${projectId}`, data)
  },

  /** 删除项目（关联需求与用例保留） */
  delete(projectId: string): Promise<ProjectDeleteResponse> {
    return del(`/projects/${projectId}`)
  }
}
