import { describe, expect, it } from 'vitest'
import { businessToRender, renderToBusiness } from '@/components/mind-map/mindMapAdapter'
import type { BusinessNode } from '@/components/mind-map/types'

const tree: BusinessNode = {
  node_id: 'root-1',
  text: '测试根节点',
  node_type: 'root',
  children: [
    {
      node_id: 'main-1',
      text: '登录模块',
      node_type: 'main_function',
      children: [
        {
          node_id: 'sub-1',
          text: '账号密码登录',
          node_type: 'sub_function',
          children: [
            { node_id: 'point-1', text: '密码错误提示', node_type: 'test_point', children: [] }
          ]
        }
      ]
    },
    { node_id: 'main-2', text: '注册模块', node_type: 'main_function', children: [] }
  ]
}

describe('mindMapAdapter', () => {
  it('业务树转换为渲染树后结构与字段正确', () => {
    const render = businessToRender(tree)

    expect(render.data).toEqual({
      text: '测试根节点',
      node_id: 'root-1',
      node_type: 'root'
    })
    expect(render.children).toHaveLength(2)
    expect(render.children?.[0].data.text).toBe('登录模块')
    expect(render.children?.[0].children?.[0].data.node_id).toBe('sub-1')
    expect(render.children?.[0].children?.[0].children?.[0].data.node_type).toBe('test_point')
  })

  it('渲染树转回业务树后 node_id 与文本保持一致', () => {
    const back = renderToBusiness(businessToRender(tree))

    expect(back).toEqual(tree)
    expect(back.children[0].children[0].node_id).toBe('sub-1')
  })

  it('空树转换后返回空子节点集合', () => {
    const empty: BusinessNode = { node_id: 'root-empty', text: '', node_type: 'root', children: [] }
    const render = businessToRender(empty)

    expect(render.data.node_id).toBe('root-empty')
    expect(render.children).toEqual([])
    expect(renderToBusiness(render)).toEqual(empty)
  })

  it('单节点树往返后保持不变', () => {
    const single: BusinessNode = { node_id: 'only-node', text: '唯一节点', node_type: 'root', children: [] }
    const back = renderToBusiness(businessToRender(single))

    expect(back.node_id).toBe('only-node')
    expect(back.text).toBe('唯一节点')
    expect(back.children).toEqual([])
  })

  it('渲染节点缺失 node_id 时回退到路径派生的稳定 ID', () => {
    const back = renderToBusiness({ data: { text: '无标识节点' }, children: [] })

    expect(back.node_id).toBe('node-root')
    expect(back.node_type).toBe('root')
    expect(back.text).toBe('无标识节点')
  })
})
