import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, resolve, sep } from 'node:path'
import { describe, expect, it, afterEach } from 'vitest'
import zhCN from '@/i18n/zh-CN'
import enUS from '@/i18n/en-US'
import { locale, setLocale, t } from '@/i18n'

const SRC_DIR = resolve(__dirname, '..')

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name)
    return statSync(full).isDirectory() ? walk(full) : [full]
  })
}

afterEach(() => {
  setLocale('zh-CN')
})

describe('i18n 字典完整性', () => {
  it('中英文键完全对齐', () => {
    expect(Object.keys(zhCN).sort()).toEqual(Object.keys(enUS).sort())
  })

  it('所有文案值非空', () => {
    for (const [key, value] of Object.entries({ ...zhCN, ...enUS })) {
      expect(String(value).trim(), `键 ${key} 的文案为空`).not.toBe('')
    }
  })

  it('代码中静态引用的 t(key) 都已定义', () => {
    const used = new Set<string>()
    const pattern = /\bt\(\s*'([^']+)'/g

    for (const file of walk(SRC_DIR)) {
      if (!file.endsWith('.vue') && !file.endsWith('.ts')) continue
      if (file.includes(`${sep}i18n${sep}`) || file.includes(`${sep}__tests__${sep}`)) continue

      const text = readFileSync(file, 'utf-8')
      let match: RegExpExecArray | null
      while ((match = pattern.exec(text)) !== null) {
        used.add(match[1])
      }
    }

    const missing = [...used].filter((key) => !(key in zhCN)).sort()
    expect(missing).toEqual([])
  })
})

describe('t() 行为', () => {
  it('默认中文并支持占位符', () => {
    expect(locale.value).toBe('zh-CN')
    expect(t('projects.total', { count: 3 })).toBe('共 3 个项目')
  })

  it('切换英文后立即生效', () => {
    setLocale('en-US')
    expect(t('nav.cases')).toBe('Test Cases')
    expect(t('projects.total', { count: 3 })).toBe('3 projects')
  })

  it('未知键原样返回，便于发现遗漏', () => {
    expect(t('not.exist.key')).toBe('not.exist.key')
  })
})
