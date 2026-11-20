/**
 * 脑图 PoC 快照 API 客户端
 *
 * 仅用于验证 simple-mind-map 与后端版本快照的闭环，
 * 正式版会迁移到 /api/v1/mindmaps/{id}/versions。
 */
import { get, post } from '@/utils/http'
import type { BusinessNode, RenderNode } from '@/components/mind-map/types'

const BASE = '/mindmaps/poc'

export interface MindMapSnapshot {
  map_id: string
  version_id: string | null
  version_no: number
  business_tree: BusinessNode | null
  render_snapshot: RenderNode | null
  change_summary: string | null
  updated_at: string | null
}

export interface MindMapPocResponse<T> {
  success: boolean
  message: string
  data: T
}

export interface SaveSnapshotPayload {
  /** 用户编辑基于的版本号，0 表示首次保存，用于乐观锁 */
  base_version: number
  business_tree: BusinessNode | null
  render_snapshot: RenderNode | null
  change_summary?: string
}

export const mindMapPocApi = {
  getSnapshot(): Promise<MindMapPocResponse<MindMapSnapshot>> {
    return get(`${BASE}/snapshot`)
  },

  saveSnapshot(payload: SaveSnapshotPayload): Promise<MindMapPocResponse<MindMapSnapshot>> {
    return post(`${BASE}/snapshot`, payload)
  }
}
