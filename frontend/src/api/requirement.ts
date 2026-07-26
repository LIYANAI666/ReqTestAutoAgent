import { get, post, put, del } from '@/utils/http'
import type { Requirement, PageResponse } from '@/types'

export const requirementApi = {
  getList(params: { page?: number; size?: number; keyword?: string }): Promise<PageResponse<Requirement>> {
    return get('/requirements', { params })
  },

  getById(id: number): Promise<Requirement> {
    return get(`/requirements/${id}`)
  },

  create(data: Partial<Requirement>): Promise<Requirement> {
    return post('/requirements', data)
  },

  update(id: number, data: Partial<Requirement>): Promise<Requirement> {
    return put(`/requirements/${id}`, data)
  },

  delete(id: number): Promise<void> {
    return del(`/requirements/${id}`)
  },

  parse(data: { requirement: string }): Promise<{ features: string[]; test_cases: string[] }> {
    return post('/requirements/parse', data)
  }
}

export const generateApi = {
  generateUI(data: { requirement: string; framework?: string }): Promise<{ test_cases: string[]; code: string }> {
    return post('/ui-tests/generate', data)
  },

  generateComprehensive(data: {
    requirement: string
    test_types?: string[]
  }): Promise<{ test_cases: Record<string, string[]> }> {
    return post('/testcases/generate', data)
  }
}