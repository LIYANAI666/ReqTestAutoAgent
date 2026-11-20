/**
 * 轻量国际化实现
 *
 * 不引入第三方依赖，只做三件事：
 * 1. 按 key 从字典取文案，缺省回退中文，再缺省回退 key；
 * 2. 支持 {name} 形式的占位符替换；
 * 3. 语言切换写入 localStorage，并同步 Element Plus 的语言包。
 */
import { computed, ref } from 'vue'
import zhCnLocale from 'element-plus/es/locale/lang/zh-cn'
import enLocale from 'element-plus/es/locale/lang/en'
import zhCN from './zh-CN'
import enUS from './en-US'

export type AppLocale = 'zh-CN' | 'en-US'

const STORAGE_KEY = 'rt_locale'

const dictionaries: Record<AppLocale, Record<string, string>> = {
  'zh-CN': zhCN,
  'en-US': enUS,
}

function readStoredLocale(): AppLocale {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'en-US' || stored === 'zh-CN') return stored
  } catch {
    // localStorage 不可用时回退默认语言
  }
  return 'zh-CN'
}

export const locale = ref<AppLocale>(readStoredLocale())

/** Element Plus 组件语言包，跟随应用语言切换 */
export const elementLocale = computed(() => (locale.value === 'en-US' ? enLocale : zhCnLocale))

export function setLocale(next: AppLocale) {
  locale.value = next
  try {
    localStorage.setItem(STORAGE_KEY, next)
  } catch {
    // 忽略持久化失败，内存态仍然生效
  }
  document.documentElement.setAttribute('lang', next)
}

/**
 * 取文案。读取 locale.value 以建立响应式依赖，
 * 语言切换后使用 t() 的模板会自动重新渲染。
 */
export function t(key: string, params?: Record<string, string | number>): string {
  const dict = dictionaries[locale.value]
  let text = dict[key] ?? zhCN[key] ?? key
  if (params) {
    for (const [name, value] of Object.entries(params)) {
      text = text.split(`{${name}}`).join(String(value))
    }
  }
  return text
}

export function useI18n() {
  return { locale, t, setLocale, elementLocale }
}

// 首屏同步 html lang 属性
document.documentElement.setAttribute('lang', locale.value)
