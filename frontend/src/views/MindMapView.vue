<script setup lang="ts">
/**
 * 思维导图编辑页
 * - 画布：复用现有 MindMapEditor（simple-mind-map），不重写渲染引擎
 * - 左侧：功能节点树 + 搜索；右侧：节点属性（名称/优先级/描述）
 * - 保存：PUT /workflow/mindmap，同时生成不可变版本快照
 * - 视图缩放/平移只更新视图，不触发业务变更（由编辑器内部区分）
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Aim,
  Back,
  Delete,
  Download,
  Plus,
  RefreshLeft,
  RefreshRight,
  Search,
  Tickets,
  Top,
  ZoomIn,
  ZoomOut
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import MindMapEditor from '@/components/mind-map/MindMapEditor.vue'
import { projectApi } from '@/api/project'
import { countBusinessNodes } from '@/components/mind-map/mindMapAdapter'
import type { BusinessNode, MindMapNodeType } from '@/components/mind-map/types'
import {
  workflowApi,
  type AnalysisRecord,
  type ImpactReport,
  type MindMapBackendNode,
  type MindMapData,
  type MindMapVersionItem
} from '@/api/workflow'
import { formatDateTime } from '@/utils/format'
import { t } from '@/i18n'

const route = useRoute()
const router = useRouter()

const editorRef = ref<InstanceType<typeof MindMapEditor> | null>(null)

const analysisId = ref('')
const analyses = ref<AnalysisRecord[]>([])
const mapData = ref<MindMapData | null>(null)
const businessTree = ref<BusinessNode | null>(null)
const nodeMeta = ref<Record<string, { priority: string; description: string }>>({})

const loading = ref(false)
const loadError = ref('')
const missingMap = ref(false)
const generating = ref(false)

const saving = ref(false)
const dirty = ref(false)
const versionNo = ref(0)
const lastSavedAt = ref<string | null>(null)
const autoSave = ref(true)
const nodeKeyword = ref('')

const selectedNode = ref<BusinessNode | null>(null)
const editForm = reactive({ label: '', priority: 'P2', description: '' })

const versionsVisible = ref(false)
const versions = ref<MindMapVersionItem[]>([])
const versionLoading = ref(false)

let autoSaveTimer: number | null = null

const priorityOptions = ['P0', 'P1', 'P2', 'P3']

const nodeTotal = computed(() => countBusinessNodes(businessTree.value))

const currentAnalysis = computed(() =>
  analyses.value.find((item) => item.analysis_id === analysisId.value)
)

const analysisOptions = computed(() =>
  analyses.value.map((item) => ({
    value: item.analysis_id,
    label: [item.source_name || item.analysis_id, item.version_name]
      .filter(Boolean)
      .join(' · ')
  }))
)

function resolveError(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detail) return detail
  const message = (error as { message?: string })?.message
  return message || fallback
}

function isNotFound(error: unknown): boolean {
  return (error as { response?: { status?: number } })?.response?.status === 404
}

function typeLabel(type: string): string {
  return t(`analysis.type.${type}`)
}

/* ===== 数据转换 ===== */
function backendToBusiness(node: MindMapBackendNode, path = 'root'): BusinessNode {
  return {
    // 缺少业务 ID 时按树路径派生，保证多次加载得到相同 ID（不使用随机数）
    node_id: node.node_id || `nd-${path}`,
    text: node.label || '',
    node_type: (node.node_type || 'test_point') as MindMapNodeType,
    children: (node.children ?? []).map((child, childIndex) =>
      backendToBusiness(child, `${path}-${childIndex + 1}`)
    )
  }
}

function collectMeta(node: MindMapBackendNode) {
  const id = node.node_id
  if (id) {
    nodeMeta.value[id] = {
      priority: node.priority || 'P2',
      description: node.description || ''
    }
  }
  ;(node.children ?? []).forEach(collectMeta)
}

function toBackendNode(node: BusinessNode): MindMapBackendNode {
  const meta = nodeMeta.value[node.node_id]
  return {
    node_id: node.node_id,
    label: node.text,
    node_type: node.node_type,
    priority: meta?.priority || 'P2',
    description: meta?.description || null,
    children: node.children.map((child) => toBackendNode(child))
  }
}

function toStructureNode(node: BusinessNode): Record<string, unknown> {
  const meta = nodeMeta.value[node.node_id]
  return {
    node_id: node.node_id,
    text: node.text,
    node_type: node.node_type,
    priority: meta?.priority || 'P2',
    description: meta?.description || null,
    children: node.children.map((child) => toStructureNode(child))
  }
}

/** 业务结构：规划与追溯使用的稳定树，不包含画布渲染信息 */
function buildBusinessStructure(tree: BusinessNode): Record<string, unknown> {
  return { root_node: toStructureNode(tree) }
}

function buildMapData(): MindMapData | null {
  const tree = editorRef.value?.getBusinessTree() ?? businessTree.value
  if (!tree) return null
  return {
    map_id: mapData.value?.map_id,
    analysis_id: analysisId.value,
    title: mapData.value?.title || tree.text,
    root_node: toBackendNode(tree)
  }
}

function applyBackendMap(data: MindMapData) {
  mapData.value = data
  nodeMeta.value = {}
  collectMeta(data.root_node)
  businessTree.value = backendToBusiness(data.root_node)
  selectedNode.value = null
  editForm.label = ''
  editForm.priority = 'P2'
  editForm.description = ''
  if (typeof data.version_no === 'number') versionNo.value = data.version_no
}

/* ===== 加载 ===== */
const projects = ref<Array<{ project_id: string; name: string }>>([])
const projectFilter = ref(
  typeof route.query.project_id === 'string' ? route.query.project_id : ''
)

async function loadProjects() {
  try {
    const result = await projectApi.getList()
    projects.value = result.items.map((item) => ({ project_id: item.project_id, name: item.name }))
  } catch {
    projects.value = []
  }
}

async function loadAnalyses() {
  try {
    const response = await workflowApi.listAnalyses(50, {
      projectId: projectFilter.value || undefined
    })
    analyses.value = response.data.items
  } catch {
    analyses.value = []
  }
}

async function onProjectFilterChange() {
  await loadAnalyses()
  const first = analyses.value[0]?.analysis_id || ''
  if (first && !analyses.value.some((item) => item.analysis_id === analysisId.value)) {
    switchAnalysis(first)
  }
}

/**
 * 画布高度由 CSS clamp 决定，数据加载瞬间容器尺寸可能还没稳定，
 * 此时 fit 会按旧尺寸算缩放，脑图会缩到左上角。延迟再适应一次。
 */
function refitCanvas() {
  window.requestAnimationFrame(() => {
    editorRef.value?.resize()
    editorRef.value?.fitView()
    window.setTimeout(() => editorRef.value?.fitView(), 180)
  })
}

async function loadMap(targetId: string) {
  if (!targetId) return
  loading.value = true
  loadError.value = ''
  missingMap.value = false
  try {
    const response = await workflowApi.getMindmap(targetId)
    const data = (response.data as { mind_map?: MindMapData })?.mind_map
    if (!data?.root_node) {
      missingMap.value = true
      mapData.value = null
      businessTree.value = null
    } else {
      applyBackendMap(data)
      await nextTick()
      if (businessTree.value) editorRef.value?.loadBusinessTree(businessTree.value)
      refitCanvas()
      lastSavedAt.value = currentAnalysis.value?.updated_at ?? null
      await loadVersions()
    }
    dirty.value = false
  } catch (error) {
    if (isNotFound(error)) {
      missingMap.value = true
      mapData.value = null
      businessTree.value = null
    } else {
      loadError.value = resolveError(error, t('mindmap.loadFailed'))
    }
  } finally {
    loading.value = false
  }
}

async function loadVersions() {
  if (!analysisId.value) return
  versionLoading.value = true
  try {
    const response = await workflowApi.listMindmapVersions(analysisId.value)
    versions.value = response.data.items
    if (versions.value.length > 0 && versionNo.value === 0) {
      versionNo.value = versions.value[0].version_no
    }
  } catch {
    versions.value = []
  } finally {
    versionLoading.value = false
  }
}

async function generateMap() {
  generating.value = true
  try {
    await workflowApi.buildMindmap(analysisId.value)
    ElMessage.success(t('mindmap.generate'))
    await loadMap(analysisId.value)
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    generating.value = false
  }
}

function switchAnalysis(value: string) {
  analysisId.value = value
  router.replace({ path: '/mindmap', query: value ? { analysis_id: value } : {} })
  void loadMap(value)
}

/* ===== 编辑 ===== */
const treeData = computed<BusinessNode[]>(() => {
  const root = businessTree.value
  if (!root) return []
  const keyword = nodeKeyword.value.trim().toLowerCase()
  if (!keyword) return [root]

  const filterNode = (node: BusinessNode): BusinessNode | null => {
    const children = node.children.map(filterNode).filter((item): item is BusinessNode => item !== null)
    const hit = node.text.toLowerCase().includes(keyword)
    if (hit || children.length > 0) {
      return { ...node, children }
    }
    return null
  }
  const filtered = filterNode(root)
  return filtered ? [filtered] : []
})

function onBusinessChange(tree: BusinessNode) {
  businessTree.value = tree
  dirty.value = true
  if (selectedNode.value && !containsNode(tree, selectedNode.value.node_id)) {
    selectedNode.value = null
  }
  if (!autoSave.value || saving.value) return
  if (autoSaveTimer !== null) window.clearTimeout(autoSaveTimer)
  autoSaveTimer = window.setTimeout(() => {
    autoSaveTimer = null
    void save(false)
  }, 1500)
}

function containsNode(node: BusinessNode, nodeId: string): boolean {
  if (node.node_id === nodeId) return true
  return node.children.some((child) => containsNode(child, nodeId))
}

function selectNode(node: BusinessNode) {
  selectedNode.value = node
  editForm.label = node.text
  editForm.priority = nodeMeta.value[node.node_id]?.priority || 'P2'
  editForm.description = nodeMeta.value[node.node_id]?.description || ''
  editorRef.value?.selectBusinessNode(node.node_id)
}

function applyNodeChanges() {
  const node = selectedNode.value
  if (!node) return
  const label = editForm.label.trim()
  if (!label) {
    ElMessage.warning(t('mindmap.label'))
    return
  }

  if (label !== node.text && !editorRef.value?.updateBusinessNodeText(node.node_id, label)) {
    ElMessage.warning(t('mindmap.applied'))
    return
  }

  nodeMeta.value = {
    ...nodeMeta.value,
    [node.node_id]: { priority: editForm.priority, description: editForm.description.trim() }
  }
  dirty.value = true
  ElMessage.success(t('mindmap.applied'))
}

/* ===== 保存 ===== */
async function save(manual = true) {
  if (!analysisId.value || saving.value) return
  const data = buildMapData()
  if (!data) {
    ElMessage.warning(t('mindmap.exportEmpty'))
    return
  }

  saving.value = true
  try {
    const summary = t(manual ? 'mindmap.saveSummary' : 'mindmap.autoSaveSummary', {
      count: nodeTotal.value
    })
    const tree = editorRef.value?.getBusinessTree() ?? businessTree.value
    const structure = tree ? buildBusinessStructure(tree) : null
    const response = await workflowApi.saveMindmap(analysisId.value, data, structure, summary)
    const saved = (response.data as { mind_map?: MindMapData })?.mind_map
    if (saved?.version_no) versionNo.value = saved.version_no
    if (saved) mapData.value = saved
    lastSavedAt.value = new Date().toISOString()
    dirty.value = false
    await loadVersions()
    if (manual) ElMessage.success(t('mindmap.savedVersion', { version: versionNo.value }))

    // 结构变更已同步到用例，明确告知影响范围，避免用户以为只是存了个版本
    const impact = (saved as unknown as { impact?: ImpactReport } | undefined)?.impact
    const renamed = impact?.renamed?.length ?? 0
    const orphaned = impact?.orphaned_cases ?? 0
    const uncovered = impact?.uncovered_nodes?.length ?? 0
    if (impact && (renamed > 0 || orphaned > 0 || uncovered > 0)) {
      ElMessage.info(t('mindmap.impactSynced', { renamed, orphaned, uncovered }))
    }
  } catch (error) {
    // 保存失败时保留画布内容与 dirty 状态，避免用户修改丢失
    ElMessage.error(resolveError(error, t('mindmap.saveFailed')))
  } finally {
    saving.value = false
  }
}

/* ===== 版本 ===== */
function openVersions() {
  versionsVisible.value = true
  void loadVersions()
}

async function loadVersion(item: MindMapVersionItem) {
  try {
    const response = await workflowApi.getMindmapVersion(item.version_id)
    const data = response.data.version.map_data
    if (!data?.root_node) {
      ElMessage.error(t('mindmap.loadVersionFailed'))
      return
    }
    applyBackendMap(data)
    await nextTick()
    if (businessTree.value) editorRef.value?.loadBusinessTree(businessTree.value)
    dirty.value = true
    versionNo.value = item.version_no
    versionsVisible.value = false
    ElMessage.success(t('mindmap.versionLoaded', { version: item.version_no }))
  } catch (error) {
    ElMessage.error(resolveError(error, t('mindmap.loadVersionFailed')))
  }
}

/* ===== 导出 ===== */
function exportJson() {
  const data = buildMapData()
  if (!data) {
    ElMessage.warning(t('mindmap.exportEmpty'))
    return
  }
  const payload = {
    analysis_id: analysisId.value,
    version_no: versionNo.value,
    exported_at: new Date().toISOString(),
    mind_map: data
  }
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `mindmap-${analysisId.value || 'export'}.json`
  link.click()
  URL.revokeObjectURL(url)
  ElMessage.success(t('mindmap.exported'))
}

/* ===== 生命周期 ===== */
onMounted(async () => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  window.addEventListener('resize', handleResize)
  const queryId = typeof route.query.analysis_id === 'string' ? route.query.analysis_id : ''
  await loadProjects()
  await loadAnalyses()
  if (queryId) {
    analysisId.value = queryId
    await loadMap(queryId)
  } else if (analyses.value.length > 0) {
    analysisId.value = analyses.value[0].analysis_id
    await loadMap(analysisId.value)
  }
})

onBeforeUnmount(() => {
  if (autoSaveTimer !== null) window.clearTimeout(autoSaveTimer)
  window.removeEventListener('beforeunload', handleBeforeUnload)
  window.removeEventListener('resize', handleResize)
})

/** 窗口尺寸变化时只让画布重新量尺寸，不重置用户当前的缩放/位置 */
function handleResize() {
  editorRef.value?.resize()
}

function handleBeforeUnload(event: BeforeUnloadEvent) {
  if (!dirty.value) return
  event.preventDefault()
  // 兼容 Chrome 对自定义提示的限制
  event.returnValue = ''
}

onBeforeRouteLeave(async () => {
  if (!dirty.value) return true
  try {
    await ElMessageBox.confirm(t('mindmap.unsavedConfirm'), t('mindmap.unsavedTitle'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
    return true
  } catch {
    return false
  }
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.mindmap')" :description="t('mindmap.desc')">
      <template #actions>
        <el-button @click="router.push('/analysis')">
          <el-icon class="btn-icon"><Back /></el-icon>
          {{ t('mindmap.backToAnalysis') }}
        </el-button>
        <el-button :disabled="!analysisId" @click="openVersions">
          <el-icon class="btn-icon"><Tickets /></el-icon>
          {{ t('mindmap.versions') }}
        </el-button>
        <el-button type="primary" :loading="saving" :disabled="!analysisId" @click="save(true)">
          {{ saving ? t('mindmap.saving') : t('mindmap.save') }}
        </el-button>
      </template>
    </PageHeader>

    <AppCard v-if="analyses.length === 0" class="state-card">
      <EmptyState
        :title="t('mindmap.needAnalysis')"
        :description="t('mindmap.needAnalysisDesc')"
        :action-text="t('mindmap.backToAnalysis')"
        @action="router.push('/analysis')"
      />
    </AppCard>

    <template v-else>
      <!-- 工具栏 -->
      <div class="toolbar">
        <div class="toolbar__group">
          <span class="toolbar__label">{{ t('analysis.scope') }}</span>
          <el-select
            v-model="projectFilter"
            class="toolbar__select"
            clearable
            :placeholder="t('analysis.allProjects')"
            @change="onProjectFilterChange"
          >
            <el-option
              v-for="item in projects"
              :key="item.project_id"
              :label="item.name"
              :value="item.project_id"
            />
          </el-select>
        </div>

        <div class="toolbar__group">
          <span class="toolbar__label">{{ t('mindmap.analysisLabel') }}</span>
          <el-select
            :model-value="analysisId"
            class="toolbar__select"
            filterable
            @update:model-value="switchAnalysis"
          >
            <el-option
              v-for="option in analysisOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </div>

        <div class="toolbar__group">
          <el-tooltip :content="t('mindmap.undo')" placement="top">
            <el-button :icon="RefreshLeft" circle @click="editorRef?.undo()" />
          </el-tooltip>
          <el-tooltip :content="t('mindmap.redo')" placement="top">
            <el-button :icon="RefreshRight" circle @click="editorRef?.redo()" />
          </el-tooltip>
          <el-tooltip :content="t('mindmap.zoomIn')" placement="top">
            <el-button :icon="ZoomIn" circle @click="editorRef?.zoomIn()" />
          </el-tooltip>
          <el-tooltip :content="t('mindmap.zoomOut')" placement="top">
            <el-button :icon="ZoomOut" circle @click="editorRef?.zoomOut()" />
          </el-tooltip>
          <el-tooltip :content="t('mindmap.fit')" placement="top">
            <el-button :icon="Aim" circle @click="editorRef?.fitView()" />
          </el-tooltip>
        </div>

        <div class="toolbar__group">
          <el-button size="small" @click="editorRef?.insertChildNode()">
            <el-icon class="btn-icon"><Plus /></el-icon>{{ t('mindmap.addChild') }}
          </el-button>
          <el-button size="small" @click="editorRef?.insertSiblingNode()">
            <el-icon class="btn-icon"><Top /></el-icon>{{ t('mindmap.addSibling') }}
          </el-button>
          <el-button size="small" type="danger" plain @click="editorRef?.removeNode()">
            <el-icon class="btn-icon"><Delete /></el-icon>{{ t('mindmap.deleteNode') }}
          </el-button>
        </div>

        <div class="toolbar__group toolbar__group--right">
          <el-switch v-model="autoSave" size="small" :active-text="t('mindmap.autoSave')" />
          <el-tag :type="dirty ? 'warning' : 'success'" effect="light" size="small">
            {{ dirty ? t('mindmap.dirty') : t('mindmap.synced') }}
          </el-tag>
          <span class="toolbar__version">
            {{ t('mindmap.currentVersion') }} v{{ versionNo }}
          </span>
          <el-button size="small" :icon="Download" @click="exportJson">
            {{ t('mindmap.exportJson') }}
          </el-button>
        </div>
      </div>

      <LoadingState v-if="loading" variant="skeleton" :rows="8" />

      <AppCard v-else-if="loadError" class="state-card">
        <ErrorState :message="loadError" show-retry @retry="loadMap(analysisId)" />
      </AppCard>

      <AppCard v-else-if="missingMap" class="state-card">
        <EmptyState
          :title="t('mindmap.notGenerated')"
          :description="t('mindmap.notGeneratedDesc')"
        >
          <el-button type="primary" :loading="generating" @click="generateMap">
            {{ generating ? t('mindmap.generating') : t('mindmap.generate') }}
          </el-button>
        </EmptyState>
      </AppCard>

      <div v-else class="mindmap-body">
        <!-- 左：节点树 -->
        <AppCard class="panel panel--left" :title="t('mindmap.nodeTree')" flush>
          <template #extra>
            <span class="count-chip">{{ nodeTotal }}</span>
          </template>
          <div class="panel__inner">
            <el-input v-model="nodeKeyword" size="small" :placeholder="t('mindmap.searchNode')" clearable>
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <el-tree
              class="node-tree"
              :data="treeData"
              node-key="node_id"
              :props="{ label: 'text', children: 'children' }"
              default-expand-all
              highlight-current
              :empty-text="t('common.empty')"
              @node-click="selectNode"
            >
              <template #default="{ data }">
                <span class="tree-node">
                  <span class="tree-node__label">{{ data.text }}</span>
                  <span class="tree-node__type">{{ typeLabel(data.node_type) }}</span>
                </span>
              </template>
            </el-tree>
          </div>
        </AppCard>

        <!-- 中：画布 -->
        <AppCard class="panel panel--canvas" flush>
          <div class="canvas-wrap">
            <MindMapEditor
              ref="editorRef"
              :initial-data="businessTree"
              theme="rt-dark"
              fit-view
              @business-change="onBusinessChange"
            />
          </div>
          <p class="canvas-hint">{{ t('mindmap.viewHint') }}</p>
        </AppCard>

        <!-- 右：节点属性 -->
        <AppCard class="panel panel--right" :title="t('mindmap.nodeProperties')">
          <div v-if="!selectedNode" class="panel__empty">
            {{ t('mindmap.noNodeSelected') }}
          </div>
          <el-form v-else label-position="top" class="prop-form">
            <el-form-item :label="t('mindmap.label')">
              <el-input v-model="editForm.label" maxlength="120" />
            </el-form-item>
            <el-form-item :label="t('mindmap.type')">
              <span class="prop-type">{{ typeLabel(selectedNode.node_type) }}</span>
            </el-form-item>
            <el-form-item :label="t('mindmap.priority')">
              <el-select v-model="editForm.priority">
                <el-option v-for="item in priorityOptions" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
            <el-form-item :label="t('mindmap.description')">
              <el-input v-model="editForm.description" type="textarea" :rows="5" maxlength="500" />
            </el-form-item>
            <el-button type="primary" class="prop-apply" @click="applyNodeChanges">
              {{ t('mindmap.apply') }}
            </el-button>
          </el-form>

          <div class="meta">
            <div class="meta__row">
              <span>{{ t('mindmap.nodeCount') }}</span>
              <span>{{ nodeTotal }}</span>
            </div>
            <div class="meta__row">
              <span>{{ t('mindmap.lastSaved') }}</span>
              <span>{{ lastSavedAt ? formatDateTime(lastSavedAt) : t('mindmap.neverSaved') }}</span>
            </div>
          </div>
        </AppCard>
      </div>
    </template>

    <!-- 版本抽屉 -->
    <el-drawer v-model="versionsVisible" :title="t('mindmap.versionList')" size="420px">
      <LoadingState v-if="versionLoading" variant="skeleton" :rows="4" />
      <EmptyState v-else-if="versions.length === 0" compact :title="t('mindmap.noVersions')" />
      <ul v-else class="version-list">
        <li v-for="item in versions" :key="item.version_id" class="version-row">
          <div class="version-row__info">
            <p class="version-row__title">
              v{{ item.version_no }}
              <el-tag v-if="item.is_confirmed" size="small" type="success" effect="plain">
                confirmed
              </el-tag>
            </p>
            <p class="version-row__summary">{{ item.change_summary || '-' }}</p>
            <p class="version-row__time">{{ formatDateTime(item.created_at) }}</p>
          </div>
          <el-button size="small" link type="primary" @click="loadVersion(item)">
            {{ t('mindmap.loadVersion') }}
          </el-button>
        </li>
      </ul>
    </el-drawer>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.state-card {
  min-height: 320px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  padding: 10px 14px;
  margin-bottom: 12px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  background: var(--rt-surface);
  box-shadow: var(--rt-shadow-sm);
}

.toolbar__group {
  display: flex;
  align-items: center;
  gap: 6px;
}

.toolbar__group--right {
  margin-left: auto;
}

.toolbar__label {
  font-size: 12px;
  color: var(--rt-text-3);
}

.toolbar__select {
  width: 220px;
}

.toolbar__version {
  font-size: 12px;
  color: var(--rt-text-2);
}

.mindmap-body {
  display: grid;
  grid-template-columns: 250px minmax(0, 1fr) 280px;
  gap: 12px;
  height: calc(100vh - 268px);
  min-height: 520px;
}

.panel {
  min-height: 0;
  overflow: hidden;
}

.panel__inner {
  display: flex;
  flex-direction: column;
  gap: 10px;
  height: 100%;
  padding: 12px;
  min-height: 0;
}

.node-tree {
  flex: 1;
  min-height: 0;
  overflow: auto;
  background: transparent;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 12.5px;
}

.tree-node__label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-node__type {
  flex-shrink: 0;
  padding: 0 5px;
  border-radius: var(--rt-radius-xs);
  background: var(--rt-surface-muted);
  color: var(--rt-text-3);
  font-size: 10px;
  line-height: 15px;
}

.count-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 7px;
  border-radius: var(--rt-radius-pill);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 11px;
}

.panel--canvas {
  display: flex;
  flex-direction: column;
}

.canvas-wrap {
  flex: 1;
  min-height: 0;
  /* 必须有确定高度：simple-mind-map 的 SVG 会把「height:100% + 自动高度父级」撑到
     2000px 以上，卡片裁切后只剩一片空白 */
  height: clamp(460px, calc(100vh - 300px), 720px);
  padding: 8px;
}

.canvas-wrap :deep(.mind-map-editor) {
  height: 100%;
}

.canvas-hint {
  margin: 0;
  padding: 0 12px 10px;
  font-size: 11px;
  color: var(--rt-text-3);
}

.panel__empty {
  padding: 24px 8px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--rt-text-3);
}

.prop-form :deep(.el-select) {
  width: 100%;
}

.prop-type {
  font-size: 13px;
  color: var(--rt-text);
}

.prop-apply {
  width: 100%;
  margin-bottom: 14px;
}

.meta {
  padding-top: 12px;
  border-top: 1px solid var(--rt-border-soft);
}

.meta__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 0;
  font-size: 12px;
  color: var(--rt-text-3);
}

.version-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.version-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
}

.version-row__info {
  min-width: 0;
}

.version-row__title {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.version-row__summary {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--rt-text-2);
  word-break: break-word;
}

.version-row__time {
  margin: 2px 0 0;
  font-size: 11px;
  color: var(--rt-text-3);
}

@media (max-width: 1400px) {
  .mindmap-body {
    grid-template-columns: 220px minmax(0, 1fr) 250px;
  }
}

@media (max-width: 1100px) {
  .mindmap-body {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
  }

  .panel--left,
  .panel--right {
    height: 320px;
  }

  .panel--canvas {
    height: 560px;
  }
}
</style>
