<script setup lang="ts">
/**
 * AI 需求分析
 * 左侧：真实分析记录列表 + 功能结构树（来自思维导图 root_node）
 * 右侧：分析状态、摘要、统计、节点详情、来源追溯
 * 上传入口调用真实 /workflow/upload，失败时原样展示后端错误。
 */
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Document,
  Edit,
  MagicStick,
  Picture,
  Refresh,
  Search,
  UploadFilled,
  WarningFilled
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import { workflowApi, type AnalysisDetail, type AnalysisRecord, type MindMapNode } from '@/api/workflow'
import { projectApi } from '@/api/project'
import { versionApi, type ProjectVersion } from '@/api/version'
import { formatDateTime } from '@/utils/format'
import { t } from '@/i18n'

const route = useRoute()

const records = ref<AnalysisRecord[]>([])
const listLoading = ref(true)
const listError = ref('')

const selectedId = ref('')
const detail = ref<AnalysisDetail | null>(null)
const detailLoading = ref(false)
const detailError = ref('')

const nodeKeyword = ref('')
const selectedNode = ref<MindMapNode | null>(null)

function resolveError(error: unknown, fallback: string): string {
  const detailText = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detailText) return detailText
  const message = (error as { message?: string })?.message
  return message || fallback
}

function sourceTypeLabel(type: string): string {
  if (type === 'image') return t('analysis.fileType.image')
  if (type === 'text') return t('analysis.fileType.text')
  return t('analysis.fileType.document')
}

function nodeTypeLabel(type: string): string {
  return t(`analysis.type.${type}`)
}

const mindmapRoot = computed<MindMapNode | null>(() => detail.value?.mind_map?.root_node ?? null)
const mainNodes = computed<MindMapNode[]>(() => mindmapRoot.value?.children ?? [])

function filterNodes(nodes: MindMapNode[], keyword: string): MindMapNode[] {
  const result: MindMapNode[] = []
  for (const node of nodes) {
    const children = filterNodes(node.children ?? [], keyword)
    const hit = (node.label || '').toLowerCase().includes(keyword)
    if (hit || children.length > 0) {
      result.push({ ...node, children })
    }
  }
  return result
}

const treeData = computed<MindMapNode[]>(() => {
  const keyword = nodeKeyword.value.trim().toLowerCase()
  return keyword ? filterNodes(mainNodes.value, keyword) : mainNodes.value
})

const counts = computed(() => {
  let main = 0
  let sub = 0
  let point = 0
  const walk = (nodes: MindMapNode[]) => {
    for (const node of nodes) {
      if (node.node_type === 'main_function') main += 1
      else if (node.node_type === 'sub_function') sub += 1
      else if (node.node_type === 'test_point') point += 1
      walk(node.children ?? [])
    }
  }
  walk(mainNodes.value)
  return { main, sub, point }
})

const selectedPath = computed<MindMapNode[]>(() => {
  const target = selectedNode.value?.node_id
  if (!target) return []
  const path: MindMapNode[] = []
  const dfs = (nodes: MindMapNode[], trail: MindMapNode[]): boolean => {
    for (const node of nodes) {
      const next = [...trail, node]
      if (node.node_id === target) {
        path.push(...next)
        return true
      }
      if (node.children?.length && dfs(node.children, next)) return true
    }
    return false
  }
  dfs(mainNodes.value, [])
  return path
})

const warnings = computed<string[]>(() => {
  if (!detail.value) return []
  const list: string[] = []
  if (!detail.value.mind_map) list.push(t('analysis.warningNoMindmap'))
  if ((detail.value.analysis.test_points?.length ?? 0) === 0) {
    list.push(t('analysis.warningNoPoints'))
  }
  return list
})

async function selectRecord(analysisId: string) {
  selectedId.value = analysisId
  selectedNode.value = null
  detailLoading.value = true
  detailError.value = ''
  try {
    const response = await workflowApi.getAnalysis(analysisId)
    detail.value = response.data
  } catch (error) {
    detail.value = null
    detailError.value = resolveError(error, t('analysis.detailError'))
  } finally {
    detailLoading.value = false
  }
}

async function loadRecords() {
  listLoading.value = true
  listError.value = ''
  try {
    const response = await workflowApi.listAnalyses(50, {
      projectId: projectId.value || undefined,
      versionId: versionId.value || undefined
    })
    records.value = response.data.items
    const queryId = typeof route.query.analysis_id === 'string' ? route.query.analysis_id : ''
    const target = queryId || selectedId.value || records.value[0]?.analysis_id || ''
    if (target && records.value.some((item) => item.analysis_id === target)) {
      await selectRecord(target)
    } else if (records.value.length > 0) {
      await selectRecord(records.value[0].analysis_id)
    } else {
      selectedId.value = ''
      detail.value = null
    }
  } catch (error) {
    records.value = []
    listError.value = resolveError(error, t('analysis.listError'))
  } finally {
    listLoading.value = false
  }
}

/* ===== 项目 / 版本筛选 ===== */
const projects = ref<Array<{ project_id: string; name: string }>>([])
const versions = ref<ProjectVersion[]>([])
const projectId = ref(typeof route.query.project_id === 'string' ? route.query.project_id : '')
const versionId = ref(typeof route.query.version_id === 'string' ? route.query.version_id : '')
const generating = ref(false)

async function loadProjects() {
  try {
    const result = await projectApi.getList()
    projects.value = result.items.map((item) => ({ project_id: item.project_id, name: item.name }))
  } catch {
    projects.value = []
  }
}

async function loadVersions() {
  if (!projectId.value) {
    versions.value = []
    return
  }
  try {
    const result = await versionApi.list(projectId.value)
    versions.value = result.data.items
  } catch {
    versions.value = []
  }
}

async function onProjectChange() {
  versionId.value = ''
  await loadVersions()
  selectedId.value = ''
  await loadRecords()
}

async function onVersionChange() {
  selectedId.value = ''
  await loadRecords()
}

async function generateFromVersion() {
  if (!projectId.value || !versionId.value) {
    ElMessage.warning(t('analysis.pickVersionFirst'))
    return
  }
  generating.value = true
  try {
    const result = await workflowApi.generateAnalysis(projectId.value, versionId.value)
    const analysisId = result.data?.analysis_id as string
    ElMessage.success(t('analysis.generateSuccess'))
    await loadVersions()
    await loadRecords()
    if (analysisId) await selectRecord(analysisId)
  } catch (error) {
    ElMessage.error(resolveError(error, t('analysis.generateFailed')))
  } finally {
    generating.value = false
  }
}

/* ===== 人工编辑分析成果 ===== */
interface EditablePoint {
  label: string
  priority: string
  description: string
}

const editVisible = ref(false)
const editSaving = ref(false)
const editSummary = ref('')
const editPoints = ref<EditablePoint[]>([])
const editAnalysisId = ref('')

function toEditablePoints(points: unknown[]): EditablePoint[] {
  return (points || []).map((raw) => {
    const item = (raw || {}) as Record<string, unknown>
    return {
      label: String(item.label ?? item.name ?? ''),
      priority: String(item.priority ?? 'P2'),
      description: String(item.description ?? '')
    }
  })
}

function openEdit() {
  if (!detail.value) return
  editAnalysisId.value = detail.value.analysis.analysis_id
  editSummary.value = detail.value.analysis.summary || ''
  editPoints.value = toEditablePoints(detail.value.analysis.test_points)
  editVisible.value = true
}

function addPoint() {
  editPoints.value.push({ label: '', priority: 'P2', description: '' })
}

function removePoint(index: number) {
  editPoints.value.splice(index, 1)
}

async function submitEdit() {
  const points = editPoints.value
    .map((item) => ({
      label: item.label.trim(),
      priority: item.priority || 'P2',
      description: item.description.trim()
    }))
    .filter((item) => item.label)
  if (points.length === 0) {
    ElMessage.warning(t('analysis.needOnePoint'))
    return
  }
  editSaving.value = true
  try {
    const result = await workflowApi.updateAnalysis(editAnalysisId.value, {
      summary: editSummary.value.trim(),
      test_points: points
    })
    const affected = Number(result.data?.impact?.affected_cases || 0)
    editVisible.value = false
    ElMessage.success(
      affected > 0
        ? t('analysis.saveAndFlagged', { count: affected })
        : t('analysis.saveSuccess')
    )
    await selectRecord(editAnalysisId.value)
    await loadRecords()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    editSaving.value = false
  }
}

/* ===== 同步下游 ===== */
const syncing = ref(false)

async function syncDownstream() {
  if (!detail.value) return
  try {
    await ElMessageBox.confirm(
      t('analysis.syncConfirm'),
      t('analysis.syncNow'),
      { type: 'warning' }
    )
  } catch {
    return
  }
  syncing.value = true
  try {
    const result = await workflowApi.syncAnalysis(detail.value.analysis.analysis_id)
    const impact = result.data?.impact || {}
    const renamed = (impact.renamed || []).length
    const orphaned = Number(impact.orphaned_cases || 0)
    const uncovered = (impact.uncovered_nodes || []).length
    ElMessage.success(
      t('analysis.syncDone', { renamed, orphaned, uncovered })
    )
    await selectRecord(detail.value.analysis.analysis_id)
    await loadRecords()
  } catch (error) {
    ElMessage.error(resolveError(error, t('analysis.syncFailed')))
  } finally {
    syncing.value = false
  }
}

/* ===== 上传 ===== */
const uploadVisible = ref(false)
const uploadFile = ref<File | null>(null)
const uploading = ref(false)
const uploadError = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

function openUpload() {
  uploadVisible.value = true
  uploadFile.value = null
  uploadError.value = ''
}

function pickFile(event: Event) {
  const input = event.target as HTMLInputElement
  uploadFile.value = input.files?.[0] ?? null
  uploadError.value = ''
  input.value = ''
}

async function submitUpload() {
  if (!uploadFile.value) {
    ElMessage.warning(t('analysis.noFile'))
    return
  }
  uploading.value = true
  uploadError.value = ''
  try {
    const response = await workflowApi.upload(uploadFile.value, undefined, {
      projectId: projectId.value || String(route.query.project_id || '') || undefined,
      versionId: versionId.value || undefined
    })
    ElMessage.success(t('analysis.uploadSuccess'))
    uploadVisible.value = false
    await loadRecords()
    if (response.analysis_id) await selectRecord(response.analysis_id)
  } catch (error) {
    uploadError.value = resolveError(error, t('common.error'))
  } finally {
    uploading.value = false
  }
}

onMounted(async () => {
  await loadProjects()
  await loadVersions()
  await loadRecords()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.analysis')" :description="t('analysis.desc')">
      <template #actions>
        <el-button @click="loadRecords">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          {{ t('analysis.refresh') }}
        </el-button>
        <el-button type="primary" @click="openUpload">
          <el-icon class="btn-icon"><UploadFilled /></el-icon>
          {{ t('analysis.upload') }}
        </el-button>
      </template>
    </PageHeader>

    <AppCard class="scope-bar">
      <div class="scope-bar__row">
        <span class="scope-bar__label">{{ t('analysis.scope') }}</span>
        <el-select
          v-model="projectId"
          clearable
          class="scope-select"
          :placeholder="t('analysis.allProjects')"
          @change="onProjectChange"
        >
          <el-option
            v-for="item in projects"
            :key="item.project_id"
            :label="item.name"
            :value="item.project_id"
          />
        </el-select>
        <el-select
          v-model="versionId"
          clearable
          class="scope-select"
          :disabled="!projectId"
          :placeholder="t('analysis.allVersions')"
          @change="onVersionChange"
        >
          <el-option
            v-for="item in versions"
            :key="item.version_id"
            :label="item.code ? `${item.name} · ${item.code}` : item.name"
            :value="item.version_id"
          />
        </el-select>
        <el-button
          type="primary"
          plain
          :icon="MagicStick"
          :loading="generating"
          :disabled="!versionId"
          @click="generateFromVersion"
        >
          {{ t('analysis.generateFromVersion') }}
        </el-button>
        <span class="scope-bar__hint">{{ t('analysis.scopeHint') }}</span>
      </div>
    </AppCard>

    <div class="analysis-layout">
      <!-- 左侧：记录 + 功能树 -->
      <div class="analysis-side">
        <AppCard :title="t('analysis.records')" flush>
          <template #extra>
            <span class="count-chip">{{ records.length }}</span>
          </template>

          <LoadingState v-if="listLoading" variant="skeleton" :rows="3" />
          <ErrorState
            v-else-if="listError"
            :message="listError"
            show-retry
            @retry="loadRecords"
          />
          <EmptyState
            v-else-if="records.length === 0"
            compact
            :title="t('analysis.recordsEmpty')"
            :action-text="t('analysis.upload')"
            @action="openUpload"
          />
          <ul v-else class="record-list">
            <li v-for="record in records" :key="record.analysis_id">
              <button
                type="button"
                class="record"
                :class="{ 'is-active': record.analysis_id === selectedId }"
                @click="selectRecord(record.analysis_id)"
              >
                <span class="record__icon">
                  <el-icon>
                    <Picture v-if="record.source_type === 'image'" />
                    <Document v-else />
                  </el-icon>
                </span>
                <span class="record__body">
                  <span class="record__name" :title="record.source_name">
                    {{ record.source_name || record.analysis_id }}
                  </span>
                  <span class="record__meta">
                    {{ sourceTypeLabel(record.source_type) }} ·
                    {{ formatDateTime(record.created_at) }}
                  </span>
                  <span class="record__stats">
                    {{ t('analysis.testPoints') }} {{ record.test_point_count }} ·
                    {{ t('analysis.cases') }} {{ record.testcase_count }}
                  </span>
                  <span v-if="record.needs_sync" class="record__flag">
                    {{ t('analysis.pendingSync') }}
                  </span>
                </span>
              </button>
            </li>
          </ul>
        </AppCard>

        <AppCard :title="t('analysis.structure')">
          <template #extra>
            <span v-if="detail?.mind_map" class="count-chip">
              {{ detail.mind_map.total_nodes ?? counts.main + counts.sub + counts.point }}
            </span>
          </template>

          <el-input v-model="nodeKeyword" size="small" :placeholder="t('analysis.searchNode')" clearable>
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <div v-if="!detail?.mind_map" class="tree-placeholder">
            {{ t('analysis.warningNoMindmap') }}
          </div>
          <el-tree
            v-else
            class="node-tree"
            :data="treeData"
            node-key="node_id"
            :props="{ label: 'label', children: 'children' }"
            default-expand-all
            highlight-current
            :empty-text="t('common.empty')"
            @node-click="(node: MindMapNode) => (selectedNode = node)"
          >
            <template #default="{ data }">
              <span class="tree-node">
                <span class="tree-node__label">{{ data.label }}</span>
                <span class="tree-node__type">{{ nodeTypeLabel(data.node_type) }}</span>
              </span>
            </template>
          </el-tree>
        </AppCard>
      </div>

      <!-- 右侧：分析详情 -->
      <AppCard class="analysis-main">
        <LoadingState v-if="detailLoading" variant="skeleton" :rows="8" />

        <ErrorState
          v-else-if="detailError"
          :message="detailError"
          show-retry
          @retry="selectedId ? selectRecord(selectedId) : loadRecords()"
        />

        <EmptyState
          v-else-if="!detail"
          :title="t('analysis.notSelected')"
          :description="t('analysis.notSelectedDesc')"
          :action-text="t('analysis.upload')"
          @action="openUpload"
        />

        <div v-else class="detail">
          <header class="detail__head">
            <div class="detail__title-group">
              <h2 class="detail__title">{{ detail.analysis.source_name || detail.analysis.analysis_id }}</h2>
              <p class="detail__meta">
                {{ t('analysis.sourceType') }}：{{ sourceTypeLabel(detail.analysis.source_type) }} ·
                {{ t('common.createdAt') }} {{ formatDateTime(detail.analysis.created_at) }}
              </p>
            </div>
            <div class="detail__actions">
              <el-button size="small" :icon="Edit" @click="openEdit">
                {{ t('analysis.editResult') }}
              </el-button>
              <StatusTag :value="detail.analysis.status" kind="project" dot />
            </div>
          </header>

          <div v-if="detail.mindmap_needs_sync" class="note note--warn sync-note">
            <el-icon><WarningFilled /></el-icon>
            <span class="sync-note__text">
              {{ detail.mindmap_sync_reason || t('analysis.syncNeeded') }}
            </span>
            <el-button size="small" type="warning" :loading="syncing" @click="syncDownstream">
              {{ t('analysis.syncNow') }}
            </el-button>
          </div>

          <p v-if="route.query.project_id" class="note note--info">
            {{ t('analysis.projectLinkNote') }}
          </p>

          <div v-for="(warning, index) in warnings" :key="index" class="note note--warn">
            <el-icon><WarningFilled /></el-icon>
            <span>{{ warning }}</span>
          </div>

          <section class="block">
            <p class="block__label">{{ t('analysis.summary') }}</p>
            <p class="block__summary">{{ detail.analysis.summary || t('common.noDescription') }}</p>
          </section>

          <section class="stats">
            <div class="stat">
              <span class="stat__value">{{ counts.main }}</span>
              <span class="stat__label">{{ t('analysis.mainFunctions') }}</span>
            </div>
            <div class="stat">
              <span class="stat__value">{{ counts.sub }}</span>
              <span class="stat__label">{{ t('analysis.subFunctions') }}</span>
            </div>
            <div class="stat">
              <span class="stat__value">{{ counts.point }}</span>
              <span class="stat__label">{{ t('analysis.testPoints') }}</span>
            </div>
            <div class="stat">
              <span class="stat__value">{{ detail.testcase_count }}</span>
              <span class="stat__label">{{ t('analysis.cases') }}</span>
            </div>
          </section>

          <section v-if="selectedNode" class="block">
            <p class="block__label">{{ t('analysis.nodeDetail') }}</p>
            <div class="node-card">
              <div class="node-card__row">
                <span class="node-card__key">{{ t('analysis.nodePath') }}</span>
                <span class="node-card__value node-card__path">
                  {{ selectedPath.map((item) => item.label).join(' / ') }}
                </span>
              </div>
              <div class="node-card__row">
                <span class="node-card__key">{{ t('analysis.type') }}</span>
                <span class="node-card__value">{{ nodeTypeLabel(selectedNode.node_type) }}</span>
              </div>
              <div class="node-card__row">
                <span class="node-card__key">{{ t('analysis.priority') }}</span>
                <span class="node-card__value">
                  <StatusTag :value="selectedNode.priority || '-'" kind="priority" />
                </span>
              </div>
              <div class="node-card__row">
                <span class="node-card__key">{{ t('analysis.nodeDescription') }}</span>
                <span class="node-card__value">
                  {{ selectedNode.description || t('common.noDescription') }}
                </span>
              </div>
            </div>
          </section>

          <section class="block">
            <p class="block__label">{{ t('analysis.trace') }}</p>
            <div class="node-card">
              <div class="node-card__row">
                <span class="node-card__key">{{ t('analysis.sourceType') }}</span>
                <span class="node-card__value">{{ sourceTypeLabel(detail.analysis.source_type) }}</span>
              </div>
              <div class="node-card__row">
                <span class="node-card__key">analysis_id</span>
                <span class="node-card__value node-card__mono">{{ detail.analysis.analysis_id }}</span>
              </div>
              <p class="node-card__hint">{{ t('analysis.traceNote') }}</p>
            </div>
          </section>
        </div>
      </AppCard>
    </div>

    <!-- 编辑分析成果 -->
    <el-dialog
      v-model="editVisible"
      :title="t('analysis.editTitle')"
      width="760px"
      align-center
      destroy-on-close
    >
      <p class="upload-hint">{{ t('analysis.editHint') }}</p>
      <el-form label-position="top">
        <el-form-item :label="t('analysis.summary')">
          <el-input
            v-model="editSummary"
            type="textarea"
            :rows="4"
            maxlength="1500"
            show-word-limit
          />
        </el-form-item>
        <el-form-item :label="t('analysis.testPoints')">
          <div class="point-editor">
            <div v-for="(point, index) in editPoints" :key="index" class="point-row">
              <el-input v-model="point.label" :placeholder="t('analysis.pointLabel')" />
              <el-select v-model="point.priority" class="point-row__priority">
                <el-option v-for="p in ['P0', 'P1', 'P2', 'P3']" :key="p" :label="p" :value="p" />
              </el-select>
              <el-input v-model="point.description" :placeholder="t('analysis.pointDesc')" />
              <el-button link type="danger" @click="removePoint(index)">
                {{ t('common.delete') }}
              </el-button>
            </div>
            <el-button size="small" plain @click="addPoint">{{ t('analysis.addPoint') }}</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="editSaving" @click="submitEdit">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 上传弹窗 -->
    <el-dialog v-model="uploadVisible" :title="t('analysis.uploadTitle')" width="520px" align-center>
      <p class="upload-hint">{{ t('analysis.uploadHint') }}</p>

      <div class="upload-picker" @click="fileInput?.click()">
        <el-icon class="upload-picker__icon"><MagicStick /></el-icon>
        <span class="upload-picker__file">
          {{ uploadFile ? uploadFile.name : t('analysis.selectFile') }}
        </span>
      </div>
      <input
        ref="fileInput"
        type="file"
        class="hidden-input"
        accept=".pdf,.docx,.md,.txt,.png,.jpg,.jpeg,.webp,.gif,.bmp"
        @change="pickFile"
      />

      <p v-if="uploadError" class="upload-error">{{ uploadError }}</p>

      <template #footer>
        <el-button :disabled="uploading" @click="uploadVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">
          {{ uploading ? t('analysis.uploading') : t('analysis.startAnalyze') }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.analysis-layout {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.analysis-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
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

/* 记录列表 */
.record-list {
  list-style: none;
  margin: 0;
  padding: 6px;
  max-height: 300px;
  overflow-y: auto;
}

.record {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 10px;
  border: 1px solid transparent;
  border-radius: var(--rt-radius-md);
  background: transparent;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.record:hover {
  background: var(--rt-surface-hover);
}

.record.is-active {
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
}

.record__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-surface);
  border: 1px solid var(--rt-border-soft);
  color: var(--rt-primary);
  flex-shrink: 0;
}

.record__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.record__name {
  font-size: 13px;
  font-weight: 500;
  color: var(--rt-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.record__meta {
  font-size: 11px;
  color: var(--rt-text-3);
}

.record__stats {
  font-size: 11px;
  color: var(--rt-text-2);
}

/* 功能树 */
.node-tree {
  margin-top: 10px;
  max-height: 420px;
  overflow-y: auto;
  background: transparent;
  --el-tree-node-hover-bg-color: var(--rt-surface-hover);
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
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
  padding: 0 6px;
  border-radius: var(--rt-radius-xs);
  background: var(--rt-surface-muted);
  color: var(--rt-text-3);
  font-size: 10.5px;
  line-height: 16px;
}

.tree-placeholder {
  margin-top: 10px;
  padding: 18px 12px;
  border: 1px dashed var(--rt-border);
  border-radius: var(--rt-radius-md);
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

/* 详情 */
.analysis-main {
  min-height: 420px;
}

.detail {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.detail__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.detail__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.scope-bar {
  margin-bottom: 16px;
}

.scope-bar__row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.scope-bar__label {
  font-size: 12px;
  font-weight: 600;
  color: var(--rt-text-3);
  letter-spacing: 0.04em;
}

.scope-select {
  width: 200px;
}

.scope-bar__hint {
  font-size: 12px;
  color: var(--rt-text-3);
}

.record__flag {
  margin-top: 4px;
  display: inline-block;
  font-size: 11px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.sync-note {
  align-items: center;
}

.sync-note__text {
  flex: 1;
}

.point-editor {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.point-row {
  display: grid;
  grid-template-columns: 1.2fr 100px 1.6fr 56px;
  gap: 8px;
  align-items: center;
}

.point-row__priority {
  width: 100%;
}

.detail__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--rt-text);
  word-break: break-word;
}

.detail__meta {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--rt-text-3);
}

.note {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--rt-radius-md);
  font-size: 12.5px;
  line-height: 1.6;
}

.note--warn {
  border: 1px solid var(--rt-warning-border);
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.note--info {
  border: 1px solid var(--rt-primary-border);
  background: var(--rt-primary-soft);
  /* 深色主题下 primary-dark 几乎与底色同色，改用亮蓝保证可读 */
  color: var(--rt-primary);
}

.block__label {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--rt-text-3);
  letter-spacing: 0.3px;
}

.block__summary {
  margin: 0;
  padding: 14px 16px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
  font-size: 13px;
  line-height: 1.75;
  color: var(--rt-text);
  white-space: pre-wrap;
  word-break: break-word;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 12px 14px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.stat__value {
  font-size: 20px;
  font-weight: 600;
  color: var(--rt-text);
  line-height: 1.2;
}

.stat__label {
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.node-card {
  padding: 6px 16px 12px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
}

.node-card__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 8px 0;
  font-size: 12.5px;
  color: var(--rt-text-2);
  border-bottom: 1px solid var(--rt-border-soft);
}

.node-card__row:last-of-type {
  border-bottom: 0;
}

.node-card__key {
  flex-shrink: 0;
  color: var(--rt-text-3);
}

.node-card__value {
  text-align: right;
  color: var(--rt-text);
  word-break: break-word;
}

.node-card__path {
  line-height: 1.6;
}

.node-card__mono {
  font-family: var(--rt-font-mono);
  font-size: 12px;
}

.node-card__hint {
  margin: 8px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

/* 上传弹窗 */
.upload-hint {
  margin: 0 0 12px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--rt-text-2);
}

.upload-picker {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px;
  border: 2px dashed var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
  cursor: pointer;
  transition: border-color 0.18s ease, background 0.18s ease;
}

.upload-picker:hover {
  border-color: var(--rt-primary);
  background: var(--rt-primary-soft);
}

.upload-picker__icon {
  font-size: 20px;
  color: var(--rt-primary);
}

.upload-picker__file {
  font-size: 13px;
  color: var(--rt-text);
  word-break: break-all;
}

.upload-error {
  margin: 12px 0 0;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-danger-soft);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--rt-danger);
  word-break: break-word;
}

.hidden-input {
  display: none;
}

.btn-icon {
  margin-right: 4px;
}

@media (max-width: 1200px) {
  .analysis-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
