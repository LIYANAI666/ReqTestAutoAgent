import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import AppCard from '@/components/ui/AppCard.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const iconStub = { template: '<i class="stub-icon"><slot /></i>' }
const buttonStub = {
  emits: ['click'],
  template: '<button class="stub-button" @click="$emit(\'click\')"><slot /></button>'
}

describe('AppCard', () => {
  it('渲染标题、副标题与右侧操作', () => {
    const wrapper = mount(AppCard, {
      props: { title: '卡片标题', subtitle: '卡片副标题' },
      slots: { default: '<p class="body-text">内容</p>', extra: '<span class="extra">操作</span>' }
    })

    expect(wrapper.find('.rt-card__title').text()).toBe('卡片标题')
    expect(wrapper.find('.rt-card__subtitle').text()).toBe('卡片副标题')
    expect(wrapper.find('.extra').exists()).toBe(true)
    expect(wrapper.find('.body-text').text()).toBe('内容')
  })

  it('flush 时内容区取消默认内边距', () => {
    const wrapper = mount(AppCard, { props: { title: '标题', flush: true } })
    expect(wrapper.find('.rt-card__body').classes()).toContain('rt-card__body--flush')
  })

  it('无标题也无 extra 时不渲染头部', () => {
    const wrapper = mount(AppCard)
    expect(wrapper.find('.rt-card__header').exists()).toBe(false)
  })

  it('footer 插槽按需渲染', () => {
    const wrapper = mount(AppCard, { slots: { footer: '<span class="foot">底部</span>' } })
    expect(wrapper.find('.rt-card__footer .foot').exists()).toBe(true)
  })
})

describe('PageHeader', () => {
  const stubs = {
    'el-breadcrumb': { template: '<nav class="crumb"><slot /></nav>' },
    'el-breadcrumb-item': { props: ['to'], template: '<span class="crumb-item"><slot /></span>' }
  }

  it('渲染标题与描述', () => {
    const wrapper = mount(PageHeader, {
      props: { title: '测试用例', description: '维护用例资产' },
      global: { stubs }
    })
    expect(wrapper.find('.rt-page-header__title').text()).toBe('测试用例')
    expect(wrapper.find('.rt-page-header__desc').text()).toBe('维护用例资产')
  })

  it('breadcrumb 为空时不渲染面包屑', () => {
    const wrapper = mount(PageHeader, { props: { title: '页面' }, global: { stubs } })
    expect(wrapper.find('.rt-page-header__breadcrumb').exists()).toBe(false)
  })

  it('传面包屑与 actions 插槽时正常渲染', () => {
    const wrapper = mount(PageHeader, {
      props: {
        title: '详情',
        breadcrumb: [{ label: '列表', to: '/list' }, { label: '详情' }]
      },
      slots: { actions: '<button class="act">新建</button>' },
      global: { stubs }
    })

    expect(wrapper.findAll('.crumb-item')).toHaveLength(2)
    expect(wrapper.find('.act').exists()).toBe(true)
  })
})

describe('EmptyState', () => {
  const global = { stubs: { 'el-icon': iconStub, 'el-button': buttonStub } }

  it('无标题时使用默认文案', () => {
    const wrapper = mount(EmptyState, { global })
    expect(wrapper.find('.rt-empty__title').text()).toBe('暂无数据')
  })

  it('展示标题、描述与操作按钮', async () => {
    const wrapper = mount(EmptyState, {
      props: { title: '还没有项目', description: '先创建一个项目', actionText: '新建项目' },
      global
    })

    expect(wrapper.text()).toContain('还没有项目')
    expect(wrapper.text()).toContain('先创建一个项目')

    await wrapper.find('.stub-button').trigger('click')
    expect(wrapper.emitted('action')).toHaveLength(1)
  })

  it('compact 使用紧凑间距类名', () => {
    const wrapper = mount(EmptyState, { props: { compact: true }, global })
    expect(wrapper.classes()).toContain('rt-empty--compact')
  })
})
