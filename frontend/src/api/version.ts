/**
 * 项目版本与版本资产 API
 * 项目 → 版本（迭代）→ 需求文档 / UI 原型图
 */
import { del, get, post, put } from '@/utils/http'

export interface ProjectVersion {
  version_id: string
  project_id: string
  name: string
  code: string | null
  description: string | null
  status: string
  sort_order: number
  requirement_count?: number
  prototype_count?: number
  analysis_count?: number
  testcase_count?: number
  created_at: string | null
  updated_at: string | null
}

export interface VersionAsset {
  asset_id: string
  project_id: string
  version_id: string
  kind: 'requirement' | 'prototype'
  file_name: string
  file_type: string
  file_size: number
  storage_path: string
  summary: string | null
  has_text: boolean
  created_at: string | null
  content_text?: string
}

export interface VersionOverview {
  version: ProjectVersion
  counts: {
    requirement: number
    prototype: number
    analysis: number
    mindmap: number
    testcase: number
    run: number
  }
  analyses: Array<{
    analysis_id: string
    source_name: string
    status: string
    created_at: string | null
  }>
}

interface Wrapped<T> {
  success: boolean
  message?: string
  total?: number
  data: T
}

export const versionApi = {
  list(projectId: string): Promise<Wrapped<{ items: ProjectVersion[] }>> {
    return get(`/projects/${projectId}/versions`)
  },

  create(
    projectId: string,
    data: { name: string; code?: string; description?: string }
  ): Promise<Wrapped<ProjectVersion>> {
    return post(`/projects/${projectId}/versions`, data)
  },

  get(versionId: string): Promise<Wrapped<ProjectVersion>> {
    return get(`/versions/${versionId}`)
  },

  update(
    versionId: string,
    data: { name?: string; code?: string; description?: string; status?: string }
  ): Promise<Wrapped<ProjectVersion>> {
    return put(`/versions/${versionId}`, data)
  },

  remove(versionId: string): Promise<Wrapped<{ version_id: string }>> {
    return del(`/versions/${versionId}`)
  },

  overview(versionId: string): Promise<Wrapped<VersionOverview>> {
    return get(`/versions/${versionId}/overview`)
  },

  listAssets(
    versionId: string,
    kind?: 'requirement' | 'prototype'
  ): Promise<Wrapped<{ items: VersionAsset[] }>> {
    return get(`/versions/${versionId}/assets`, { params: kind ? { kind } : undefined })
  },

  upload(
    versionId: string,
    file: File,
    options?: { kind?: 'requirement' | 'prototype'; summary?: string }
  ): Promise<Wrapped<VersionAsset>> {
    const form = new FormData()
    form.append('file', file)
    if (options?.kind) form.append('kind', options.kind)
    if (options?.summary) form.append('summary', options.summary)
    return post(`/versions/${versionId}/assets`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000
    })
  },

  removeAsset(assetId: string): Promise<Wrapped<{ asset_id: string }>> {
    return del(`/assets/${assetId}`)
  },

  /** 原型图预览：接口需要 Authorization 头，不能直接用 img src，先取 blob */
  assetBlob(assetId: string): Promise<Blob> {
    return get(`/assets/${assetId}/file`, { responseType: 'blob' })
  },

  assetFileUrl(assetId: string): string {
    return `/api/v1/assets/${assetId}/file`
  }
}
