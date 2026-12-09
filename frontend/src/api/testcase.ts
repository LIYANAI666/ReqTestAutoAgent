import { get, post, put, del } from '@/utils/http'
import type {
  TestCase,
  TestSuite,
  TestCaseVersion,
  Stats,
  PageResponse
} from '@/types'

/** 用例库变更审计记录 */
export interface TestCaseAudit {
  id: number
  test_id: string
  action: string
  user_id?: string | null
  changed_by?: string | null
  changed_at?: string | null
  ip_address?: string | null
}

export const testcaseApi = {
  getList(params: { page?: number; size?: number; keyword?: string }): Promise<PageResponse<TestCase>> {
    return get('/testcases', { params })
  },

  get(id: number): Promise<TestCase> {
    return get(`/testcases/${id}`)
  },

  create(data: Partial<TestCase>): Promise<TestCase> {
    return post('/testcases', data)
  },

  update(id: number, data: Partial<TestCase>): Promise<TestCase> {
    return put(`/testcases/${id}`, data)
  },

  delete(id: number): Promise<void> {
    return del(`/testcases/${id}`)
  },

  restore(id: number): Promise<TestCase> {
    return post(`/testcases/${id}/restore`)
  },

  getStats(): Promise<Stats> {
    return get('/testcases/stats')
  },

  search(keyword: string): Promise<TestCase[]> {
    return get('/testcases', { params: { keyword } })
  },

  // ===== 测试用例库API（用户隔离） =====
  getLibraryList(params: {
    page?: number; page_size?: number; project_id?: string; version_id?: string;
    needs_review?: boolean;
    module?: string; test_type?: string; priority?: string;
    status?: string; keyword?: string
  }): Promise<PageResponse<TestCase>> {
    return get('/testcases/library', { params })
  },

  createLibrary(data: Partial<TestCase> & { tags?: string[] }): Promise<TestCase> {
    return post('/testcases/library', data)
  },

  updateLibrary(id: number, data: Partial<TestCase> & { version?: number; tags?: string[] }): Promise<TestCase> {
    return put(`/testcases/library/${id}`, data)
  },

  deleteLibrary(id: number): Promise<void> {
    return del(`/testcases/library/${id}`)
  },

  hardDeleteLibrary(id: number): Promise<{ success: boolean; deleted_test_id: string; reordered_count: number }> {
    return del(`/testcases/library/${id}/hard`)
  },

  batchHardDeleteLibrary(ids: number[]): Promise<{ success: boolean; deleted_count: number; deleted_test_ids: string[]; reordered_count: number }> {
    return post('/testcases/library/batch/hard-delete', { ids })
  },

  restoreLibrary(id: number): Promise<TestCase> {
    return post(`/testcases/library/${id}/restore`)
  },

  batchCreateLibrary(
    data: Array<Partial<TestCase> & { tags?: string[] }>
  ): Promise<{ success: boolean; created_count: number; failed_count: number }> {
    return post('/testcases/library/batch', { cases: data })
  },

  batchDeleteLibrary(ids: number[]): Promise<{ success: boolean; count: number }> {
    return del('/testcases/library/batch/delete', { data: { ids } })
  },

  /**
   * 变更历史：后端直接返回数组（按时间倒序）
   */
  getHistory(id: number): Promise<TestCaseAudit[]> {
    return get(`/testcases/library/${id}/history`)
  },

  /** 用例版本列表（不含快照内容） */
  listVersions(id: number): Promise<TestCaseVersion[]> {
    return get(`/testcases/library/${id}/versions`)
  },

  /** 指定版本的完整快照 */
  getVersion(id: number, version: number): Promise<TestCaseVersion> {
    return get(`/testcases/library/${id}/versions/${version}`)
  },

  /** 回滚到指定版本（生成新版本） */
  rollbackVersion(id: number, version: number): Promise<TestCase> {
    return post(`/testcases/library/${id}/versions/${version}/rollback`)
  },

  getLibraryStats(): Promise<Record<string, any>> {
    return get('/testcases/library/stats')
  }
}

export const suiteApi = {
  getList(params?: { project_id?: string }): Promise<TestSuite[]> {
    return get('/testcases/suites', { params })
  },

  create(data: { name: string; description?: string; project_id?: string }): Promise<TestSuite> {
    return post('/testcases/suites', data)
  }
}
