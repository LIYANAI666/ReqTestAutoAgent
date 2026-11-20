<template>
  <div class="review-page">
    <header class="page-header">
      <h1>需求转测试用例</h1>
      <p>输入需求 → AI 生成测试点脑图 → 人工审核确认 → 自动规划并生成用例</p>
    </header>

    <!-- 第一步：需求输入 -->
    <el-card class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>1. 需求输入</span>
          <el-tag v-if="taskId" size="small" type="info">{{ taskId }}</el-tag>
        </div>
      </template>

      <el-input
        v-model="requirementText"
        type="textarea"
        :rows="5"
        placeholder="粘贴需求文档内容，例如：未登录用户点击结算需跳转登录；库存为 0 时不可下单……"
        aria-label="需求文本"
      />
      <div class="actions">
        <el-button type="primary" :loading="starting" :disabled="!requirementText.trim()" @click="handleStart">
          开始分析
        </el-button>
        <el-button v-if="taskId && stage === 'mindmap_review'" @click="handleCancel">取消任务</el-button>
        <span v-if="status" class="status-text">
          当前状态：<el-tag size="small" :type="statusTagType">{{ statusLabel }}</el-tag>
        </span>
      </div>
    </el-card>

    <!-- 第二步：脑图审核 -->
    <el-card v-if="interrupt" class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>2. 测试点脑图审核</span>
          <span class="hint">可直接双击节点修改文字，改动会同步到下方树结构</span>
        </div>
      </template>

      <div class="mindmap-wrap">
        <MindMapEditor :initial-data="mapTree" @business-change="onTreeChange" />
      </div>

      <div class="review-footer">
        <el-tag type="info">节点数：{{ nodeCount }}</el-tag>
        <el-tag v-if="edited" type="warning">有未提交的修改</el-tag>
        <el-button type="primary" :loading="confirming" @click="handleConfirm">
          {{ edited ? '保存修改并生成用例' : '确认脑图并生成用例' }}
        </el-button>
      </div>
    </el-card>

    <!-- 第三步：执行结果 -->
    <el-card v-if="planSummary || validation || errors.length" class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>3. 执行结果</span>
        </div>
      </template>

      <el-descriptions :column="3" border>
        <el-descriptions-item label="测试点数量">{{ planSummary?.total_test_points ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="计划用例数">{{ planSummary?.total_estimated_cases ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="实际生成数">{{ validation?.total ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="测试点覆盖率">
          {{ validation ? Math.round(validation.coverage_ratio * 100) + '%' : '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="重复率">
          {{ validation ? Math.round(validation.duplicate_ratio * 100) + '%' : '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="无效用例">{{ validation?.invalid ?? '-' }}</el-descriptions-item>
      </el-descriptions>

      <el-alert
        v-if="errors.length"
        class="error-box"
        type="error"
        :closable="false"
        :title="String(errors[0]?.reason || '执行失败')"
      />

      <div v-if="validation && validation.missing_test_points?.length" class="warn-box">
        <el-alert
          type="warning"
          :closable="false"
          :title="`仍有 ${validation.missing_test_points.length} 个测试点未被覆盖`"
        />
      </div>

      <div class="actions">
        <el-button
          v-if="status === 'completed'"
          type="success"
          @click="goCases"
        >
          查看生成的用例
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
/**
 * 需求 → 测试点脑图 → 人工确认 → 自动生成用例
 *
 * 关键点：
 * - 脑图数据来自后端 interrupt 载荷，编辑结果回传 map_data；
 * - confirm 之后图会继续执行，需要轮询状态直到终态。
 */
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import MindMapEditor from '@/components/mind-map/MindMapEditor.vue'
import type { BusinessNode } from '@/components/mind-map/types'
import {
  cancelGraphWorkflow,
  confirmGraphWorkflow,
  getGraphWorkflow,
  startGraphWorkflow,
  type GraphStatus,
  type ReviewInterrupt,
  type WorkflowNode
} from '@/api/workflowGraph'

const router = useRouter()

const requirementText = ref('')
const starting = ref(false)
const confirming = ref(false)
const taskId = ref('')
const analysisId = ref('')
const stage = ref('')
const status = ref('')
const interrupt = ref<ReviewInterrupt | null>(null)
const mapTree = ref<BusinessNode | null>(null)
const originalJson = ref('')
const errors = ref<Array<Record<string, unknown>>>([])
const planSummary = ref<GraphStatus['plan_summary']>(undefined)
const validation = ref<GraphStatus['validation']>(undefined)
let pollTimer: number | null = null

const TYPE_BY_LEVEL = ['root', 'main_function', 'sub_function', 'test_point'] as const

function toBusinessNode(node: WorkflowNode, level = 0): BusinessNode {
  const type = (node.node_type as BusinessNode['node_type']) || TYPE_BY_LEVEL[Math.min(level, 3)]
  return {
    node_id: node.node_id,
    text: node.text || '未命名节点',
    node_type: type,
    children: (node.children || []).map((child) => toBusinessNode(child, level + 1))
  }
}

function countNodes(node: BusinessNode | null): number {
  if (!node) return 0
  return 1 + node.children.reduce((sum, child) => sum + countNodes(child), 0)
}

const nodeCount = computed(() => countNodes(mapTree.value))
const edited = computed(() => Boolean(mapTree.value) && JSON.stringify(mapTree.value) !== originalJson.value)

const STATUS_LABELS: Record<string, string> = {
  running: '执行中',
  awaiting_mindmap_review: '等待审核',
  planning_done: '规划完成',
  awaiting_plan: '等待规划',
  completed: '已完成',
  failed: '失败',
  needs_user_input: '需要人工处理',
  cancelled: '已取消',
  not_found: '任务不存在'
}

const statusLabel = computed(() => STATUS_LABELS[status.value] || status.value || '-')
const statusTagType = computed(() => {
  if (status.value === 'completed') return 'success'
  if (status.value === 'failed' || status.value === 'needs_user_input') return 'danger'
  if (status.value === 'awaiting_mindmap_review') return 'warning'
  return 'info'
})

function applyStatus(data: GraphStatus) {
  taskId.value = data.task_id
  analysisId.value = data.analysis_id || analysisId.value
  stage.value = data.stage
  status.value = data.status
  errors.value = data.errors || []
  planSummary.value = data.plan_summary
  validation.value = data.validation

  if (data.interrupt) {
    interrupt.value = data.interrupt
    if (!mapTree.value) {
      const tree = toBusinessNode(data.interrupt.root_node)
      mapTree.value = tree
      originalJson.value = JSON.stringify(tree)
    }
  }
}

async function handleStart() {
  starting.value = true
  stopPolling()
  mapTree.value = null
  originalJson.value = ''
  interrupt.value = null
  planSummary.value = undefined
  validation.value = undefined
  try {
    const data = await startGraphWorkflow({ requirement_text: requirementText.value })
    applyStatus(data)
    if (data.status === 'failed') {
      ElMessage.error(String(data.errors?.[0]?.reason || '分析失败'))
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '启动失败')
  } finally {
    starting.value = false
  }
}

function onTreeChange(tree: BusinessNode) {
  mapTree.value = tree
}

async function handleConfirm() {
  if (!taskId.value) return
  confirming.value = true
  try {
    const payload = {
      decision: edited.value ? ('edit' as const) : ('confirm' as const),
      map_data: {
        map_id: interrupt.value?.map_id || '',
        total_nodes: nodeCount.value,
        root_node: mapTree.value
      },
      comment: edited.value ? '用户在线修改后确认' : '确认测试点'
    }
    const data = await confirmGraphWorkflow(taskId.value, payload)
    applyStatus(data)
    interrupt.value = null
    if (data.status === 'failed') {
      ElMessage.error(String(data.errors?.[0]?.reason || '生成失败'))
    } else {
      startPolling()
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '确认失败')
  } finally {
    confirming.value = false
  }
}

async function handleCancel() {
  if (!taskId.value) return
  try {
    applyStatus(await cancelGraphWorkflow(taskId.value))
    ElMessage.info('任务已取消')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '取消失败')
  }
}

function startPolling() {
  stopPolling()
  const startedAt = Date.now()
  pollTimer = window.setInterval(async () => {
    if (!taskId.value) return stopPolling()
    try {
      const data = await getGraphWorkflow(taskId.value)
      applyStatus(data)
      if (['completed', 'failed', 'cancelled', 'needs_user_input'].includes(data.status)) {
        stopPolling()
        if (data.status === 'completed') ElMessage.success('用例生成完成')
      }
    } catch {
      // 单次轮询失败不终止，等待下一轮
    }
    if (Date.now() - startedAt > 180000) {
      stopPolling()
      ElMessage.warning('生成耗时较长，请稍后刷新状态')
    }
  }, 2000)
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function goCases() {
  router.push({ path: '/workflow-cases', query: { analysis_id: analysisId.value } })
}

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.review-page {
  padding: 20px;
  max-width: 1200px;
  margin: 0 auto;
}

.page-header h1 {
  margin: 0 0 6px;
  font-size: 22px;
}

.page-header p {
  margin: 0 0 16px;
  color: #6b7280;
  font-size: 13px;
}

.section {
  margin-bottom: 16px;
  border-radius: 10px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
}

.hint {
  font-size: 12px;
  font-weight: 400;
  color: #9ca3af;
}

.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.status-text {
  font-size: 13px;
  color: #6b7280;
}

.mindmap-wrap {
  height: 480px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  overflow: hidden;
}

.review-footer {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.error-box,
.warn-box {
  margin-top: 12px;
}
</style>
