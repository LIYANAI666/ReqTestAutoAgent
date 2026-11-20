<template>
  <div class="mindmap-poc">
    <el-card shadow="never">
      <template #header>
        <div class="mindmap-poc__header">
          <div>
            <h3 class="mindmap-poc__title">Simple Mind Map 集成 PoC</h3>
            <p class="mindmap-poc__subtitle">
              验证脑图渲染、编辑、撤销重做、业务变更与视图变更区分、后端快照恢复
            </p>
          </div>
          <el-tag :type="dirty ? 'warning' : 'success'" effect="light">
            {{ dirty ? '有未保存修改' : '已同步' }}
          </el-tag>
        </div>
      </template>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="操作说明"
        description="点击节点选中后，可用下方按钮增删节点；双击节点或按 F2 可编辑文本；拖动节点可跨父节点移动。画布平移/缩放只记录视图变化，不会生成业务版本。"
        class="mindmap-poc__tip"
      />

      <el-space wrap class="mindmap-poc__toolbar">
        <el-button type="primary" aria-label="保存版本" :loading="saving" @click="saveNow">保存版本</el-button>
        <el-button aria-label="从后端重新加载" @click="reloadFromServer">从后端重新加载</el-button>
        <el-button aria-label="撤销" @click="editorRef?.undo()">撤销</el-button>
        <el-button aria-label="重做" @click="editorRef?.redo()">重做</el-button>
        <el-button aria-label="添加子节点" @click="editorRef?.insertChildNode()">添加子节点</el-button>
        <el-button aria-label="添加同级节点" @click="editorRef?.insertSiblingNode()">添加同级节点</el-button>
        <el-button type="danger" plain aria-label="删除节点" @click="editorRef?.removeNode()">删除节点</el-button>
        <el-switch v-model="autoSaveEnabled" active-text="自动保存" />
      </el-space>

      <el-descriptions :column="4" border size="small" class="mindmap-poc__stats">
        <el-descriptions-item label="当前版本">
          v{{ versionNo }}
        </el-descriptions-item>
        <el-descriptions-item label="节点总数">
          {{ nodeTotal }}
        </el-descriptions-item>
        <el-descriptions-item label="上次保存">
          {{ lastSavedAt || '暂无' }}
        </el-descriptions-item>
        <el-descriptions-item label="视图变更次数">
          {{ viewChangeCount }}
        </el-descriptions-item>
      </el-descriptions>

      <div class="mindmap-poc__body">
        <section class="mindmap-poc__panel" aria-label="测试点节点列表">
          <p class="mindmap-poc__panel-title">节点列表（点击选中）</p>
          <div class="mindmap-poc__node-list">
            <el-button
              v-for="item in flatNodes"
              :key="item.node_id"
              size="small"
              text
              class="mindmap-poc__node-item"
              :class="{ 'is-selected': item.node_id === selectedNodeId }"
              :aria-label="`选择节点：${item.text}`"
              @click="selectNode(item)"
            >
              {{ '　'.repeat(item.depth) }}{{ item.text }}
            </el-button>
          </div>
          <p class="mindmap-poc__panel-title">当前选中：{{ selectedNodeText || '未选中' }}</p>
          <el-input
            v-model="editText"
            size="small"
            placeholder="节点文本"
            aria-label="节点文本"
            :disabled="!selectedNodeId"
          />
          <el-button
            size="small"
            aria-label="更新节点文本"
            :disabled="!selectedNodeId"
            class="mindmap-poc__apply"
            @click="applyNodeText"
          >
            更新节点文本
          </el-button>
        </section>

        <div class="mindmap-poc__canvas">
          <MindMapEditor
            ref="editorRef"
            :initial-data="businessTree"
            @business-change="onBusinessChange"
            @view-change="onViewChange"
          />
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
/**
 * 独立 PoC 页面：不接入正式业务流程，只验证 simple-mind-map 的集成可行性。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import MindMapEditor from '@/components/mind-map/MindMapEditor.vue'
import type { BusinessNode } from '@/components/mind-map/types'
import { countBusinessNodes } from '@/components/mind-map/mindMapAdapter'
import { mindMapPocApi, type MindMapSnapshot } from '@/api/mindmapPoc'

const editorRef = ref<InstanceType<typeof MindMapEditor> | null>(null)

const businessTree = ref<BusinessNode | null>(null)
const versionNo = ref(0)
const saving = ref(false)
const dirty = ref(false)
const autoSaveEnabled = ref(true)
const lastSavedAt = ref<string | null>(null)
const viewChangeCount = ref(0)

// 节点列表面板：为画布提供可访问的节点选择与文本编辑入口
const selectedNodeId = ref('')
const editText = ref('')

let autoSaveTimer: number | null = null

const nodeTotal = computed(() => countBusinessNodes(businessTree.value))

interface FlatNodeItem {
  node_id: string
  text: string
  depth: number
}

const flatNodes = computed<FlatNodeItem[]>(() => {
  const list: FlatNodeItem[] = []
  const walk = (node: BusinessNode | null, depth: number) => {
    if (!node) return
    list.push({ node_id: node.node_id, text: node.text, depth })
    node.children.forEach((child) => walk(child, depth + 1))
  }
  walk(businessTree.value, 0)
  return list
})

const selectedNodeText = computed(
  () => flatNodes.value.find((item) => item.node_id === selectedNodeId.value)?.text ?? ''
)

function selectNode(item: FlatNodeItem) {
  if (!editorRef.value?.selectBusinessNode(item.node_id)) {
    ElMessage.warning('画布中未找到该节点，请尝试“从后端重新加载”')
    return
  }
  selectedNodeId.value = item.node_id
  editText.value = item.text
}

function applyNodeText() {
  if (!editorRef.value?.updateBusinessNodeText(selectedNodeId.value, editText.value)) {
    ElMessage.warning('更新失败：节点不存在或文本为空')
    return
  }
  ElMessage.success('节点文本已更新')
}

/** 4 层测试点树：根节点 → 主功能 → 子功能 → 测试点 */
function buildDemoTree(): BusinessNode {
  return {
    node_id: 'root',
    text: '电商下单流程',
    node_type: 'root',
    children: [
      {
        node_id: 'mf-cart',
        text: '购物车',
        node_type: 'main_function',
        children: [
          {
            node_id: 'sf-add',
            text: '添加商品',
            node_type: 'sub_function',
            children: [
              { node_id: 'tp-add-1', text: '未登录添加商品', node_type: 'test_point', children: [] },
              { node_id: 'tp-add-2', text: '库存为 0 时添加商品', node_type: 'test_point', children: [] }
            ]
          },
          {
            node_id: 'sf-count',
            text: '修改数量',
            node_type: 'sub_function',
            children: [
              { node_id: 'tp-count-1', text: '数量改为 0', node_type: 'test_point', children: [] }
            ]
          }
        ]
      },
      {
        node_id: 'mf-order',
        text: '订单支付',
        node_type: 'main_function',
        children: [
          {
            node_id: 'sf-coupon',
            text: '优惠券支付',
            node_type: 'sub_function',
            children: [
              { node_id: 'tp-coupon-1', text: '优惠券已过期', node_type: 'test_point', children: [] },
              { node_id: 'tp-coupon-2', text: '未满足使用门槛', node_type: 'test_point', children: [] }
            ]
          }
        ]
      }
    ]
  }
}

function applySnapshot(snapshot: MindMapSnapshot) {
  versionNo.value = snapshot.version_no ?? 0
  lastSavedAt.value = snapshot.updated_at
  businessTree.value = snapshot.business_tree ?? buildDemoTree()
  dirty.value = false
}

/** 读取后端最新快照并渲染到画布 */
async function loadSnapshot(): Promise<MindMapSnapshot | null> {
  let snapshot: MindMapSnapshot | null = null
  try {
    const res = await mindMapPocApi.getSnapshot()
    snapshot = res.data
  } catch {
    ElMessage.warning('读取后端快照失败，已使用本地示例树')
  }
  if (snapshot) {
    applySnapshot(snapshot)
  } else {
    businessTree.value = buildDemoTree()
    dirty.value = false
  }
  // 等待组件 watch 完成 setData 后再用完整快照覆盖视图配置
  await nextTick()
  if (snapshot?.render_snapshot) {
    editorRef.value?.loadSnapshot(snapshot.render_snapshot)
  } else if (businessTree.value) {
    editorRef.value?.loadBusinessTree(businessTree.value)
  }
  return snapshot
}

function containsNode(node: BusinessNode | null, nodeId: string): boolean {
  if (!node) return false
  if (node.node_id === nodeId) return true
  return node.children.some((child) => containsNode(child, nodeId))
}

function onBusinessChange(tree: BusinessNode) {
  businessTree.value = tree
  dirty.value = true
  // 节点被删除后清理选中状态，避免面板指向不存在的节点
  if (selectedNodeId.value && !containsNode(tree, selectedNodeId.value)) {
    selectedNodeId.value = ''
    editText.value = ''
  }
  if (!autoSaveEnabled.value) return
  if (autoSaveTimer !== null) window.clearTimeout(autoSaveTimer)
  autoSaveTimer = window.setTimeout(() => {
    autoSaveTimer = null
    void saveNow(true)
  }, 1500)
}

/** 视图变化只更新计数，绝不触发业务保存 */
function onViewChange() {
  viewChangeCount.value += 1
}

async function saveNow(silent = false) {
  if (saving.value) return
  const tree = editorRef.value?.getBusinessTree() ?? businessTree.value
  const renderSnapshot = editorRef.value?.getRenderSnapshot() ?? null
  saving.value = true
  try {
    const res = await mindMapPocApi.saveSnapshot({
      base_version: versionNo.value,
      business_tree: tree,
      render_snapshot: renderSnapshot,
      change_summary: tree ? `自动保存：共 ${countBusinessNodes(tree)} 个节点` : '自动保存'
    })
    versionNo.value = res.data.version_no
    lastSavedAt.value = res.data.updated_at
    dirty.value = false
    if (!silent) ElMessage.success(`已保存为 v${res.data.version_no}`)
  } catch (error: any) {
    const status = error?.response?.status
    if (status === 409) {
      ElMessage.error('版本冲突：后端已有更新的版本，请先“从后端重新加载”')
    } else {
      ElMessage.error('保存失败，请稍后重试')
    }
  } finally {
    saving.value = false
  }
}

async function reloadFromServer() {
  if (autoSaveTimer !== null) {
    window.clearTimeout(autoSaveTimer)
    autoSaveTimer = null
  }
  dirty.value = false
  await loadSnapshot()
  ElMessage.success('已从后端恢复最新快照')
}

onMounted(loadSnapshot)

onBeforeUnmount(() => {
  if (autoSaveTimer !== null) {
    window.clearTimeout(autoSaveTimer)
    autoSaveTimer = null
  }
})
</script>

<style scoped>
.mindmap-poc {
  padding: 16px;
}

.mindmap-poc__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.mindmap-poc__title {
  margin: 0;
  font-size: 18px;
}

.mindmap-poc__subtitle {
  margin: 6px 0 0;
  color: #909399;
  font-size: 13px;
}

.mindmap-poc__tip {
  margin-bottom: 12px;
}

.mindmap-poc__toolbar {
  margin-bottom: 12px;
}

.mindmap-poc__stats {
  margin-bottom: 12px;
}

.mindmap-poc__body {
  display: flex;
  gap: 12px;
  align-items: stretch;
}

.mindmap-poc__panel {
  width: 220px;
  flex: none;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 10px;
  background: #fff;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mindmap-poc__panel-title {
  margin: 0;
  font-size: 12px;
  color: #606266;
}

.mindmap-poc__node-list {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 2px;
}

.mindmap-poc__node-item {
  justify-content: flex-start;
  text-align: left;
}

.mindmap-poc__node-item.is-selected {
  color: var(--el-color-primary);
  font-weight: 600;
}

.mindmap-poc__apply {
  width: 100%;
}

.mindmap-poc__canvas {
  flex: 1;
  min-width: 0;
  height: 560px;
}
</style>
