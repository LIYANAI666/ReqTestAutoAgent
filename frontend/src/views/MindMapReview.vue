<template>
  <div class="review-page">
    <header class="page-header">
      <h1>{{ t('workflow.title') }}</h1>
      <p>{{ t('workflow.desc') }}</p>
    </header>

    <!-- 第一步：需求输入 -->
    <el-card class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>{{ t('workflow.stepInput') }}</span>
          <el-tag v-if="taskId" size="small" type="info">{{ taskId }}</el-tag>
        </div>
      </template>

      <el-input
        v-model="requirementText"
        type="textarea"
        :rows="5"
        :placeholder="t('workflow.requirementPlaceholder')"
        :aria-label="t('workflow.requirementAria')"
      />
      <div class="actions">
        <el-button type="primary" :loading="starting" :disabled="!requirementText.trim()" @click="handleStart">
          {{ t('workflow.start') }}
        </el-button>
        <el-button v-if="taskId && stage === 'mindmap_review'" @click="handleCancel">{{ t('workflow.cancelTask') }}</el-button>
        <span v-if="status" class="status-text">
          {{ t('workflow.currentStatus') }}<el-tag size="small" :type="statusTagType">{{ statusLabel }}</el-tag>
        </span>
      </div>
    </el-card>

    <!-- 第二步：脑图审核 -->
    <el-card v-if="interrupt" class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>{{ t('workflow.stepReview') }}</span>
          <span class="hint">{{ t('workflow.reviewHint') }}</span>
        </div>
      </template>

      <div class="mindmap-wrap">
        <MindMapEditor :initial-data="mapTree" @business-change="onTreeChange" />
      </div>

      <div class="review-footer">
        <el-tag type="info">{{ t('workflow.nodeCount', { count: nodeCount }) }}</el-tag>
        <el-tag v-if="edited" type="warning">{{ t('workflow.uncommitted') }}</el-tag>
        <el-button type="primary" :loading="confirming" @click="handleConfirm">
          {{ edited ? t('workflow.saveAndGenerate') : t('workflow.confirmAndGenerate') }}
        </el-button>
      </div>
    </el-card>

    <!-- 第三步：执行结果 -->
    <el-card v-if="planSummary || validation || errors.length" class="section" shadow="never">
      <template #header>
        <div class="section-title">
          <span>{{ t('workflow.stepResult') }}</span>
        </div>
      </template>

      <el-descriptions :column="3" border>
        <el-descriptions-item :label="t('workflow.totalTestPoints')">{{ planSummary?.total_test_points ?? '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('workflow.estimatedCases')">{{ planSummary?.total_estimated_cases ?? '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('workflow.generatedCases')">{{ validation?.total ?? '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('workflow.coverage')">
          {{ validation ? Math.round(validation.coverage_ratio * 100) + '%' : '-' }}
        </el-descriptions-item>
        <el-descriptions-item :label="t('workflow.duplicateRate')">
          {{ validation ? Math.round(validation.duplicate_ratio * 100) + '%' : '-' }}
        </el-descriptions-item>
        <el-descriptions-item :label="t('workflow.invalidCases')">{{ validation?.invalid ?? '-' }}</el-descriptions-item>
      </el-descriptions>

      <el-alert
        v-if="errors.length"
        class="error-box"
        type="error"
        :closable="false"
        :title="String(errors[0]?.reason || t('workflow.executionFailed'))"
      />

      <div v-if="validation && validation.missing_test_points?.length" class="warn-box">
        <el-alert
          type="warning"
          :closable="false"
          :title="t('workflow.missingPoints', { count: validation.missing_test_points.length })"
        />
      </div>

      <div class="actions">
        <el-button
          v-if="status === 'completed'"
          type="success"
          @click="goCases"
        >
          {{ t('workflow.viewCases') }}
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
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useI18n } from '@/i18n'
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
import { showQualityWarning, showTaskFailure } from '@/utils/workflowFeedback'

const router = useRouter()
const route = useRoute()
const { t } = useI18n()

const requirementText = ref('')
const starting = ref(false)
const confirming = ref(false)
const taskId = ref('')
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
    text: node.text || t('workflow.unnamedNode'),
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
  running: 'workflow.status.running',
  awaiting_mindmap_review: 'workflow.status.awaitingMindmapReview',
  planning_done: 'workflow.status.planningDone',
  awaiting_plan: 'workflow.status.awaitingPlan',
  completed: 'workflow.status.completed',
  failed: 'workflow.status.failed',
  needs_user_input: 'workflow.status.needsUserInput',
  cancelled: 'workflow.status.cancelled',
  not_found: 'workflow.status.notFound'
}

const statusLabel = computed(() => {
  const key = STATUS_LABELS[status.value]
  return key ? t(key) : status.value || '-'
})
const statusTagType = computed(() => {
  if (status.value === 'completed') return 'success'
  if (status.value === 'failed' || status.value === 'needs_user_input') return 'danger'
  if (status.value === 'awaiting_mindmap_review') return 'warning'
  return 'info'
})

function applyStatus(data: GraphStatus) {
  taskId.value = data.task_id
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
      // 按错误类型弹针对性提示（余额不足→去充值/换模型；密钥失效→改配置）
      const feedback = await showTaskFailure(data, t('workflow.msg.analysisFailed'))
      if (feedback?.route) router.push(feedback.route)
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || t('workflow.msg.startFailed'))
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
      comment: edited.value ? t('workflow.comment.edited') : t('workflow.comment.confirmed')
    }
    const data = await confirmGraphWorkflow(taskId.value, payload)
    applyStatus(data)
    interrupt.value = null
    if (data.status === 'failed') {
      const feedback = await showTaskFailure(data, t('workflow.msg.generateFailed'))
      if (feedback?.route) router.push(feedback.route)
    } else {
      startPolling()
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || t('workflow.msg.confirmFailed'))
  } finally {
    confirming.value = false
  }
}

async function handleCancel() {
  if (!taskId.value) return
  try {
    applyStatus(await cancelGraphWorkflow(taskId.value))
    ElMessage.info(t('workflow.msg.cancelled'))
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || t('workflow.msg.cancelFailed'))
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
        if (data.status === 'completed') {
          ElMessage.success(t('workflow.msg.completed'))
          // 用例已生成，但一致性/逻辑可能不达标——此时提示用户逐条核对
          if (await showQualityWarning(data.validation)) router.push('/testcases')
        } else if (data.status === 'failed') {
          const feedback = await showTaskFailure(data, t('workflow.msg.generateFailed'))
          if (feedback?.route) router.push(feedback.route)
        }
      }
    } catch {
      // 单次轮询失败不终止，等待下一轮
    }
    if (Date.now() - startedAt > 180000) {
      stopPolling()
      ElMessage.warning(t('workflow.msg.timeout'))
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
  router.push('/testcases')
}

onBeforeUnmount(stopPolling)

/**
 * 从通知点进来时带 ?task=GR-xxx：恢复该任务而不是停在空白页。
 * 未在审核中断点的任务（已完成/失败）也照实展示状态，避免用户以为任务丢了。
 */
onMounted(async () => {
  // 从演示模式点「用这段需求跑一遍」进来：把预置需求带进输入框，用户配置模型后即可直接跑
  if (String(route.query.from || '') === 'demo') {
    try {
      const preset = sessionStorage.getItem('rt_demo_requirement')
      if (preset) {
        requirementText.value = preset
        sessionStorage.removeItem('rt_demo_requirement')
      }
    } catch {
      /* storage 不可用时保持空白，不影响后续手动输入 */
    }
  }

  const queryTask = String(route.query.task || '').trim()
  if (!queryTask) return
  try {
    const data = await getGraphWorkflow(queryTask)
    applyStatus(data)
    if (data.status === 'completed') {
      ElMessage.success(t('workflow.msg.completed'))
    } else if (data.status === 'failed') {
      await showTaskFailure(data, t('workflow.msg.generateFailed'))
    } else if (data.status === 'running') {
      startPolling()
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || t('workflow.msg.loadFailed'))
  }
})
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
  color: var(--rt-text-2);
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
  color: var(--rt-text-3);
}

.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.status-text {
  font-size: 13px;
  color: var(--rt-text-2);
}

.mindmap-wrap {
  height: 480px;
  border: 1px solid var(--rt-border);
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
