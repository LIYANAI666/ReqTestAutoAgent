import { describe, expect, it } from 'vitest'
import { buildTaskPayload, collectModelOptions } from '@/utils/taskModels'

describe('collectModelOptions', () => {
  it('去重并保持出现顺序', () => {
    const options = collectModelOptions([
      { model_name: 'gpt-4o-mini' },
      { model_name: 'deepseek-chat' },
      { model_name: 'gpt-4o-mini' }
    ])
    expect(options).toEqual(['gpt-4o-mini', 'deepseek-chat'])
  })

  it('过滤空值与空白模型名', () => {
    const options = collectModelOptions([
      { model_name: '  ' },
      { model_name: null },
      {},
      { model_name: ' qwen-max ' }
    ])
    expect(options).toEqual(['qwen-max'])
  })
})

describe('buildTaskPayload', () => {
  it('只提交白名单任务并 trim 空值', () => {
    const payload = buildTaskPayload({
      analysis: ' deepseek-chat ',
      generation: '',
      vision: undefined,
      unknown: 'ignored'
    })
    expect(payload).toEqual({ analysis: 'deepseek-chat', generation: '', vision: '' })
  })

  it('支持自定义任务键集合', () => {
    expect(buildTaskPayload({ analysis: 'm1' }, ['analysis'])).toEqual({ analysis: 'm1' })
  })
})
