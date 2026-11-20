import { describe, expect, it, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import StatusTag from '@/components/ui/StatusTag.vue'
import { setLocale } from '@/i18n'

afterEach(() => setLocale('zh-CN'))

describe('StatusTag', () => {
  it('测试结果：英文枚举映射为中文并按语气着色', () => {
    const cases = [
      { value: 'passed', label: '通过', tone: 'success' },
      { value: 'failed', label: '失败', tone: 'danger' },
      { value: 'blocked', label: '阻塞', tone: 'warning' },
      { value: 'not_run', label: '未执行', tone: 'neutral' }
    ]

    for (const item of cases) {
      const wrapper = mount(StatusTag, { props: { value: item.value, kind: 'result' } })
      expect(wrapper.text()).toBe(item.label)
      expect(wrapper.classes()).toContain(`rt-status-tag--${item.tone}`)
    }
  })

  it('中文结果值同样可识别', () => {
    const wrapper = mount(StatusTag, { props: { value: '通过', kind: 'result' } })
    expect(wrapper.text()).toBe('通过')
    expect(wrapper.classes()).toContain('rt-status-tag--success')
  })

  it('项目状态映射', () => {
    const wrapper = mount(StatusTag, { props: { value: 'active', kind: 'project' } })
    expect(wrapper.text()).toBe('进行中')
    expect(wrapper.classes()).toContain('rt-status-tag--primary')
  })

  it('优先级按 P0-P3 着色且保留原值', () => {
    const p0 = mount(StatusTag, { props: { value: 'p0', kind: 'priority' } })
    expect(p0.text()).toBe('p0')
    expect(p0.classes()).toContain('rt-status-tag--danger')

    const p3 = mount(StatusTag, { props: { value: 'P3', kind: 'priority' } })
    expect(p3.classes()).toContain('rt-status-tag--neutral')
  })

  it('未知值不吞掉内容，回退为中性色', () => {
    const wrapper = mount(StatusTag, { props: { value: '自定义状态', kind: 'result' } })
    expect(wrapper.text()).toBe('自定义状态')
    expect(wrapper.classes()).toContain('rt-status-tag--neutral')
  })

  it('dot 控制圆点渲染', () => {
    const withDot = mount(StatusTag, { props: { value: 'active', kind: 'project', dot: true } })
    expect(withDot.find('.rt-status-tag__dot').exists()).toBe(true)

    const withoutDot = mount(StatusTag, { props: { value: 'active', kind: 'project' } })
    expect(withoutDot.find('.rt-status-tag__dot').exists()).toBe(false)
  })

  it('英文界面下输出英文文案', () => {
    setLocale('en-US')
    const wrapper = mount(StatusTag, { props: { value: 'passed', kind: 'result' } })
    expect(wrapper.text()).toBe('Passed')
  })
})
