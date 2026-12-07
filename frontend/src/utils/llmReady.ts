/**
 * 「现在能不能调模型」的统一判定。
 *
 * 生成类功能（新建项目 → 上传 → AI 需求分析）依赖模型配置，未配置时调用必然失败。
 * 与其让用户走到最后一步才看到报错，不如在入口处就判定并引导去配置。
 *
 * 判定口径与后端一致：
 * 1) 用户在「AI 模型管理」里保存过、且启用、且带密钥的配置 → 可用；
 * 2) 否则看健康检查的 llm 字段（`.env` 全局密钥这条回退路径）是否为 healthy；
 * 3) 探测本身失败（网络/接口异常）时**不阻断**，交给真实调用报错，
 *    避免因为一次探测抖动把用户挡在门外。
 */
import { llmApi, type ProviderConfig } from '@/api/llm'
import { getHealth } from '@/api/system'

/** 是否存在可直接使用的模型配置：启用 + 有密钥，两者缺一不可 */
export function hasUsableProvider(items: ProviderConfig[] | undefined | null): boolean {
  if (!Array.isArray(items)) return false
  return items.some((item) => Boolean(item?.is_enabled) && Boolean(item?.has_api_key))
}

/** 健康检查里 llm=healthy 表示 `.env` 全局密钥可用 */
export function healthImpliesReady(llm: string | undefined | null): boolean {
  return llm === 'healthy'
}

/** 综合判定：任一来源可用即视为就绪 */
export async function isLlmReady(): Promise<boolean> {
  const [providers, health] = await Promise.allSettled([llmApi.list(), getHealth()])

  if (providers.status === 'fulfilled' && hasUsableProvider(providers.value?.data?.items)) {
    return true
  }
  if (health.status === 'fulfilled' && healthImpliesReady(health.value?.llm)) {
    return true
  }
  // 两个探测都没成功：不阻断，让真实调用给出具体错误
  if (providers.status === 'rejected' && health.status === 'rejected') return true
  return false
}
