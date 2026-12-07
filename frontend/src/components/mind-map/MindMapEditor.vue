<template>
  <div class="mind-map-editor">
    <!-- SVG 画布对屏幕阅读器属于装饰性内容，节点语义由外层节点列表面板提供 -->
    <div
      ref="containerRef"
      class="mind-map-editor__canvas"
      aria-hidden="true"
    ></div>
  </div>
</template>

<script setup lang="ts">
/**
 * simple-mind-map 的 Vue 3 封装组件。
 *
 * 职责边界：
 * - 只负责创建/销毁实例、事件注册与解绑、尺寸自适应；
 * - 业务树与渲染树的转换交给 mindMapAdapter；
 * - 不在组件内部做持久化，持久化策略由父级（store / view）决定。
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import MindMap from 'simple-mind-map'
import Drag from 'simple-mind-map/src/plugins/Drag.js'
import 'simple-mind-map/dist/simpleMindMap.esm.css'
import { businessToRender, renderToBusiness } from './mindMapAdapter'
import type { BusinessNode, RenderNode } from './types'
import { useI18n } from '@/i18n'

// 节点拖拽（含跨父节点移动）由 Drag 插件提供，需在创建实例前注册一次
MindMap.usePlugin(Drag)

/**
 * 深色主题：simple-mind-map 内置只有 default（浅色画布），
 * 在深空控制台里会变成一块刺眼的白板，这里按设计令牌注册一套暗色主题。
 */
const DARK_THEME = 'rt-dark'
let darkThemeRegistered = false
function ensureDarkTheme() {
  if (darkThemeRegistered) return
  darkThemeRegistered = true
  // 库的 d.ts 未声明 defineTheme / view，这里按运行时 API 收窄类型
  const ThemeableMindMap = MindMap as unknown as {
    defineTheme: (name: string, config: Record<string, unknown>) => void
  }
  ThemeableMindMap.defineTheme(DARK_THEME, {
    backgroundColor: 'transparent',
    lineColor: 'rgba(120, 170, 255, 0.34)',
    lineWidth: 1,
    root: {
      shape: 'rectangle',
      fillColor: 'rgba(34, 211, 238, 0.16)',
      color: '#EAF1FF',
      borderColor: 'rgba(34, 211, 238, 0.55)',
      borderWidth: 1,
      borderRadius: 6,
      fontSize: 16,
      fontWeight: 'bold'
    },
    second: {
      shape: 'rectangle',
      fillColor: 'rgba(13, 21, 35, 0.94)',
      color: '#EAF1FF',
      borderColor: 'rgba(120, 170, 255, 0.4)',
      borderWidth: 1,
      borderRadius: 6,
      fontSize: 14
    },
    node: {
      shape: 'rectangle',
      fillColor: 'rgba(13, 21, 35, 0.94)',
      color: '#A9BAD3',
      borderColor: 'rgba(120, 170, 255, 0.22)',
      borderWidth: 1,
      borderRadius: 6,
      fontSize: 13
    },
    generalization: {
      fillColor: 'rgba(13, 21, 35, 0.94)',
      color: '#A9BAD3',
      borderColor: 'rgba(120, 170, 255, 0.22)'
    }
  })
}

const props = defineProps<{
  initialData: BusinessNode | null
  readonly?: boolean
  /** 画布主题：default（浅色）| rt-dark（深空控制台） */
  theme?: 'default' | 'rt-dark'
  /** 首次渲染后自动缩放到适合画布（只读展示场景用） */
  fitView?: boolean
}>()

const emit = defineEmits<{
  (e: 'business-change', tree: BusinessNode): void
  (e: 'view-change', view: unknown): void
}>()

const containerRef = ref<HTMLElement | null>(null)
let mindMap: MindMap | null = null
let resizeObserver: ResizeObserver | null = null
// 记录最近一次已同步的业务树 JSON：
// setData()/setFullData() 内部会触发一次 data_change，属于程序化加载，
// 不能把它当成用户编辑，否则会自动保存出内容相同的新版本。
let lastEmittedJson = props.initialData ? JSON.stringify(props.initialData) : ''

const { t } = useI18n()

const DEFAULT_ROOT: RenderNode = {
  data: { text: t('mindmapEditor.rootNode'), node_id: 'root', node_type: 'root' },
  children: []
}

function syncLastEmitted() {
  if (!mindMap) return
  lastEmittedJson = JSON.stringify(renderToBusiness(mindMap.getData() as RenderNode))
}

/** data_change：业务树发生变更 */
function onDataChange(data: RenderNode | null) {
  if (!data || !mindMap) return
  const tree = renderToBusiness(data)
  const json = JSON.stringify(tree)
  if (json === lastEmittedJson) return
  lastEmittedJson = json
  emit('business-change', tree)
}

/** view_data_change：仅画布平移/缩放变化，不产生业务版本 */
function onViewDataChange(view: unknown) {
  emit('view-change', view)
}

// simple-mind-map 首次渲染是异步的：渲染完成前调用 setData/setFullData
// 会残留初始节点，因此先排队，等首个 node_tree_render_end 后再应用。
let firstRenderDone = false
let pendingBusiness: BusinessNode | null = null
let pendingRender: RenderNode | null = null
// 渲染完成后需要把整棵树缩放到画布内（宽树在窄容器里会被裁掉）
let pendingFit = Boolean(props.fitView)

function onRenderEnd() {
  if (pendingFit) {
    pendingFit = false
    ;(mindMap as unknown as { view?: { fit: () => void } } | null)?.view?.fit()
  }
  if (firstRenderDone) return
  firstRenderDone = true
  if (pendingBusiness) {
    const tree = pendingBusiness
    pendingBusiness = null
    mindMap?.setData(businessToRender(tree))
    syncLastEmitted()
  }
  if (pendingRender) {
    const snapshot = pendingRender
    pendingRender = null
    mindMap?.setFullData(snapshot)
    syncLastEmitted()
  }
}

onMounted(() => {
  if (!containerRef.value) return
  const renderData = props.initialData
    ? businessToRender(props.initialData)
    : DEFAULT_ROOT

  const theme = props.theme === 'rt-dark' ? DARK_THEME : 'default'
  if (theme === DARK_THEME) ensureDarkTheme()

  mindMap = new MindMap({
    el: containerRef.value,
    data: renderData,
    layout: 'logicalStructure',
    theme,
    readonly: Boolean(props.readonly)
  })

  // 必须在构造后立即注册：首次渲染为异步，监听器能赶上首个渲染完成事件
  mindMap.on('node_tree_render_end', onRenderEnd)
  mindMap.on('data_change', onDataChange)
  mindMap.on('view_data_change', onViewDataChange)

  resizeObserver = new ResizeObserver(() => {
    mindMap?.resize()
  })
  resizeObserver.observe(containerRef.value)
})

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (mindMap) {
    // 先解绑自定义监听，避免 destroy 过程中再次触发业务回调
    mindMap.off('node_tree_render_end', onRenderEnd)
    mindMap.off('data_change', onDataChange)
    mindMap.off('view_data_change', onViewDataChange)
    mindMap.destroy()
    mindMap = null
  }
})

// 父级主动替换数据（如刷新后恢复快照）时重新加载
watch(
  () => props.initialData,
  (next) => {
    if (!mindMap || !next) return
    // 父级往往只是回存 data_change 冒泡出去的同一棵树：
    // 这种回灌再 setData 会清空撤销历史，必须跳过
    if (JSON.stringify(next) === lastEmittedJson) return
    if (!firstRenderDone) {
      pendingBusiness = next
      return
    }
    mindMap.setData(businessToRender(next))
    if (props.fitView) pendingFit = true
    syncLastEmitted()
  }
)

/** 获取 simple-mind-map 完整快照（含布局/主题/视图） */
function getRenderSnapshot(): RenderNode | null {
  return mindMap ? (mindMap.getData(true) as RenderNode) : null
}

/** 获取当前业务树 */
function getBusinessTree(): BusinessNode | null {
  if (!mindMap) return null
  return renderToBusiness(mindMap.getData() as RenderNode)
}

/** 用完整快照恢复画布 */
function loadSnapshot(snapshot: RenderNode) {
  if (!mindMap) return
  if (!firstRenderDone) {
    pendingRender = snapshot
    return
  }
  mindMap.setFullData(snapshot)
  syncLastEmitted()
}

/** 用业务树恢复画布 */
function loadBusinessTree(tree: BusinessNode) {
  if (!mindMap) return
  if (!firstRenderDone) {
    pendingBusiness = tree
    return
  }
  mindMap.setData(businessToRender(tree))
  syncLastEmitted()
}

function undo() {
  mindMap?.execCommand('BACK')
}

function redo() {
  mindMap?.execCommand('FORWARD')
}

/** 为当前选中节点插入子节点（需先选中节点） */
function insertChildNode() {
  mindMap?.execCommand('INSERT_CHILD_NODE')
}

/** 为当前选中节点插入同级节点（需先选中节点） */
function insertSiblingNode() {
  mindMap?.execCommand('INSERT_NODE')
}

/** 删除当前选中节点 */
function removeNode() {
  mindMap?.execCommand('REMOVE_NODE')
}

/** 在库的节点实例树中按业务 node_id 查找节点（renderer.root 才是实例树） */
function findLibraryNodeByBusinessId(nodeId: string): any | null {
  if (!mindMap) return null
  const rootNode = (mindMap as any).renderer?.root
  const walk = (node: any): any | null => {
    if (!node) return null
    // 新建节点只有库生成的 uid，没有业务 node_id，两者都要匹配
    const dataId = node.getData?.('node_id')
    const uid = node.getData?.('uid')
    if (dataId === nodeId || uid === nodeId) return node
    const children = node.children || []
    for (const child of children) {
      const found = walk(child)
      if (found) return found
    }
    return null
  }
  return walk(rootNode)
}

/** 选中指定业务节点（供节点列表面板调用） */
function selectBusinessNode(nodeId: string): boolean {
  const node = findLibraryNodeByBusinessId(nodeId)
  if (!node || !mindMap) return false
  // INSERT_NODE / REMOVE_NODE 依赖 renderer.activeNodeList，
  // 只执行 SET_NODE_ACTIVE 不会把节点登记到激活列表里
  const renderer = (mindMap as any).renderer
  renderer.clearActiveNode()
  renderer.addNodeToActiveList(node)
  renderer.emitNodeActiveEvent(node)
  return true
}

/** 修改指定业务节点的文本 */
function updateBusinessNodeText(nodeId: string, text: string): boolean {
  const node = findLibraryNodeByBusinessId(nodeId)
  if (!node || !mindMap || !text.trim()) return false
  mindMap.execCommand('SET_NODE_TEXT', node, text.trim())
  return true
}

function resize() {
  mindMap?.resize()
}

/** 画布缩放：视图操作，不触发业务变更与版本保存 */
type ViewControls = {
  scaleUp?: () => void
  scaleDown?: () => void
  fit?: () => void
}

function viewControls(): ViewControls | undefined {
  return (mindMap as unknown as { view?: ViewControls } | null)?.view
}

function zoomIn() {
  viewControls()?.scaleUp?.()
}

function zoomOut() {
  viewControls()?.scaleDown?.()
}

/** 适应画布 */
function fitView() {
  viewControls()?.fit?.()
}

defineExpose({
  getRenderSnapshot,
  getBusinessTree,
  loadSnapshot,
  loadBusinessTree,
  undo,
  redo,
  insertChildNode,
  insertSiblingNode,
  removeNode,
  selectBusinessNode,
  updateBusinessNodeText,
  resize,
  zoomIn,
  zoomOut,
  fitView
})
</script>

<style scoped>
.mind-map-editor {
  width: 100%;
  height: 100%;
  min-height: 480px;
}

.mind-map-editor__canvas {
  width: 100%;
  height: 100%;
  min-height: 480px;
  border: 1px solid var(--rt-border);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.045);
}
</style>
