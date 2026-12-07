import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/llm', () => ({ llmApi: { list: vi.fn() } }))
vi.mock('@/api/system', () => ({ getHealth: vi.fn() }))

import { llmApi } from '@/api/llm'
import { getHealth } from '@/api/system'
import type { ProviderConfig } from '@/api/llm'
import { hasUsableProvider, healthImpliesReady, isLlmReady } from '@/utils/llmReady'

const mockedList = vi.mocked(llmApi.list)
const mockedHealth = vi.mocked(getHealth)

function provider(overrides: Partial<ProviderConfig> = {}): ProviderConfig {
  return {
    config_id: 'cfg-1',
    name: '默认配置',
    provider: 'deepseek',
    base_url: 'https://api.deepseek.com/v1',
    model_name: 'deepseek-chat',
    has_api_key: true,
    key_mask: 'sk-****1234',
    is_enabled: true,
    is_default: true,
    last_test_status: 'success',
    last_test_message: null,
    last_test_latency_ms: 120,
    last_tested_at: null,
    created_at: null,
    updated_at: null,
    ...overrides
  }
}

function listResult(items: ProviderConfig[]) {
  return { success: true, total: items.length, data: { items } }
}

function healthResult(llm: string) {
  return {
    status: 'healthy',
    version: '1.0.0',
    database: 'healthy',
    cache: 'healthy',
    vector_store: 'healthy',
    llm,
    timestamp: ''
  }
}

beforeEach(() => {
  mockedList.mockReset()
  mockedHealth.mockReset()
})

describe('hasUsableProvider', () => {
  it('启用且有密钥才算可用', () => {
    expect(hasUsableProvider([provider()])).toBe(true)
  })

  it('未启用或没有密钥都不算可用', () => {
    expect(hasUsableProvider([provider({ is_enabled: false })])).toBe(false)
    expect(hasUsableProvider([provider({ has_api_key: false })])).toBe(false)
  })

  it('空列表 / undefined 视为不可用', () => {
    expect(hasUsableProvider([])).toBe(false)
    expect(hasUsableProvider(undefined)).toBe(false)
  })
})

describe('healthImpliesReady', () => {
  it('只有 healthy 代表全局密钥可用', () => {
    expect(healthImpliesReady('healthy')).toBe(true)
    expect(healthImpliesReady('not_configured')).toBe(false)
    expect(healthImpliesReady('unhealthy: 401')).toBe(false)
    expect(healthImpliesReady(undefined)).toBe(false)
  })
})

describe('isLlmReady', () => {
  it('用户配置了可用模型即视为就绪，不看健康检查', async () => {
    mockedList.mockResolvedValue(listResult([provider()]))
    mockedHealth.mockResolvedValue(healthResult('not_configured'))
    await expect(isLlmReady()).resolves.toBe(true)
  })

  it('没有用户配置但全局密钥可用（health=healthy）也算就绪', async () => {
    mockedList.mockResolvedValue(listResult([]))
    mockedHealth.mockResolvedValue(healthResult('healthy'))
    await expect(isLlmReady()).resolves.toBe(true)
  })

  it('两边都没有配置时返回未就绪', async () => {
    mockedList.mockResolvedValue(listResult([]))
    mockedHealth.mockResolvedValue(healthResult('not_configured'))
    await expect(isLlmReady()).resolves.toBe(false)
  })

  it('两个探测都失败时不阻断用户', async () => {
    mockedList.mockRejectedValue(new Error('network down'))
    mockedHealth.mockRejectedValue(new Error('network down'))
    await expect(isLlmReady()).resolves.toBe(true)
  })

  it('配置接口挂了但健康检查明确未配置时，仍判定未就绪', async () => {
    mockedList.mockRejectedValue(new Error('500'))
    mockedHealth.mockResolvedValue(healthResult('not_configured'))
    await expect(isLlmReady()).resolves.toBe(false)
  })
})
