<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Refresh } from '@element-plus/icons-vue'
import { testcaseApi } from '@/api/testcase'
import ErrorState from '@/components/ErrorState.vue'
import { useI18n } from '@/i18n'
import { formatDateTime } from '@/utils/format'
import {
  SNAPSHOT_FIELDS,
  diffSnapshots,
  formatSnapshotValue,
  type SnapshotDiffRow
} from '@/utils/versionDiff'
import type { TestCase, TestCaseVersion } from '@/types'

const { t } = useI18n()

const route = useRoute()
const testcase = ref<TestCase | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const caseId = computed(() => Number(route.params.id))

const priorityMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  P0: 'danger',
  P1: 'warning',
  P2: 'info',
  P3: 'success'
}

const statusMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  '草稿': 'info',
  '待审核': 'warning',
  '已通过': 'success',
  '待执行': 'primary',
  '执行中': 'info',
  '已完成': 'success'
}

function resolveError(e: unknown, fallback: string): string {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  const message = (e as { message?: string })?.message
  return detail || message || fallback
}

async function loadDetail() {
  loading.value = true
  error.value = null
  try {
    const id = caseId.value
    if (!id || isNaN(id)) {
      error.value = t('caseDetail.invalidId')
      return
    }
    testcase.value = await testcaseApi.get(id)
    if (!testcase.value) {
      error.value = t('caseDetail.notFound')
    }
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || t('caseDetail.loadFailed')
    testcase.value = null
  } finally {
    loading.value = false
  }
}

/* ===== 版本历史 ===== */
const versions = ref<TestCaseVersion[]>([])
const versionsLoading = ref(false)
const versionsError = ref('')
const versionCache = new Map<number, Record<string, unknown>>()

const snapshotVisible = ref(false)
const snapshotLoading = ref(false)
const snapshot = ref<TestCaseVersion | null>(null)

const compareVisible = ref(false)
const compareLoading = ref(false)
const compareForm = reactive({ left: 0, right: 0 })
const compareRows = ref<SnapshotDiffRow[]>([])
const compareChanged = computed(() => compareRows.value.filter((row) => row.changed))
const rollbackingVersion = ref<number | null>(null)

const compareOptions = computed(() => [
  { value: 0, label: t('caseDetail.version.current') },
  ...versions.value.map((item) => ({ value: item.version, label: `v${item.version}` }))
])

const snapshotTitle = computed(() =>
  t('caseDetail.version.snapshotTitle', { version: snapshot.value?.version ?? '' })
)

async function loadVersions() {
  const id = caseId.value
  if (!id || isNaN(id)) return
  versionsLoading.value = true
  versionsError.value = ''
  try {
    versions.value = await testcaseApi.listVersions(id)
  } catch (e) {
    versionsError.value = resolveError(e, t('caseDetail.version.loadFailed'))
  } finally {
    versionsLoading.value = false
  }
}

/** 当前用例按快照字段结构映射，便于与历史快照对比 */
function currentSnapshot(): Record<string, unknown> {
  const data = testcase.value
  if (!data) return {}
  const raw = data as unknown as Record<string, unknown>
  return {
    title: data.title,
    description: data.description,
    priority: data.priority,
    status: data.status,
    module: data.module,
    preconditions: data.preconditions,
    steps: data.test_steps,
    postconditions: raw.postconditions,
    test_data: data.test_data,
    expected_result: data.expected_result
  }
}

async function resolveSnapshot(version: number): Promise<Record<string, unknown>> {
  if (version === 0) return currentSnapshot()
  const cached = versionCache.get(version)
  if (cached) return cached
  const row = await testcaseApi.getVersion(caseId.value, version)
  const snapshotData = (row.snapshot ?? {}) as Record<string, unknown>
  versionCache.set(version, snapshotData)
  return snapshotData
}

async function openSnapshot(row: TestCaseVersion) {
  snapshotVisible.value = true
  snapshotLoading.value = true
  snapshot.value = null
  try {
    snapshot.value = await testcaseApi.getVersion(caseId.value, row.version)
  } catch (e) {
    ElMessage.error(resolveError(e, t('caseDetail.version.loadFailed')))
    snapshotVisible.value = false
  } finally {
    snapshotLoading.value = false
  }
}

function openCompare(row: TestCaseVersion) {
  compareForm.left = row.version
  compareForm.right = 0
  compareVisible.value = true
  compareRows.value = []
  runCompare()
}

async function runCompare() {
  if (!testcase.value) return
  compareLoading.value = true
  try {
    const [left, right] = await Promise.all([
      resolveSnapshot(compareForm.left),
      resolveSnapshot(compareForm.right)
    ])
    compareRows.value = diffSnapshots(left, right)
  } catch (e) {
    ElMessage.error(resolveError(e, t('caseDetail.version.loadFailed')))
  } finally {
    compareLoading.value = false
  }
}

async function rollbackVersion(row: TestCaseVersion) {
  try {
    await ElMessageBox.confirm(
      t('caseDetail.version.rollbackConfirm', { version: row.version }),
      t('caseDetail.version.rollback'),
      { type: 'warning', confirmButtonText: t('common.confirm'), cancelButtonText: t('common.cancel') }
    )
  } catch {
    return
  }

  rollbackingVersion.value = row.version
  try {
    const updated = await testcaseApi.rollbackVersion(caseId.value, row.version)
    testcase.value = updated
    versionCache.clear()
    ElMessage.success(t('caseDetail.version.rolledBack', { version: updated.version }))
    await loadVersions()
  } catch (e) {
    ElMessage.error(resolveError(e, t('caseDetail.version.rollbackFailed')))
  } finally {
    rollbackingVersion.value = null
  }
}

function actionText(action: string): string {
  const key = `caseDetail.version.action.${action}`
  const text = t(key)
  return text === key ? action : text
}

function actionType(action: string): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
  if (action === 'create') return 'success'
  if (action === 'update') return 'primary'
  if (action === 'rollback') return 'warning'
  if (action === 'delete') return 'danger'
  return 'info'
}

function fieldLabel(labelKey: string): string {
  return t(labelKey)
}

onMounted(() => {
  loadDetail()
  loadVersions()
})

const goBack = () => {
  window.history.back()
}
</script>

<template>
  <div class="testcase-detail">
    <div class="header">
      <el-button :icon="ArrowLeft" @click="goBack">{{ t('caseDetail.backToList') }}</el-button>
    </div>

    <!-- Loading Skeleton -->
    <div v-if="loading" class="detail-skeleton">
      <el-skeleton :rows="10" animated />
    </div>

    <!-- Error State -->
    <ErrorState
      v-else-if="error"
      :message="error"
      :show-retry="true"
      @retry="loadDetail"
    />

    <!-- Detail Content -->
    <el-card v-else-if="testcase" class="detail-card">
      <template #header>
        <div class="card-header">
          <span class="card-title">{{ testcase.title }}</span>
          <el-tag :type="statusMap[testcase.status] || 'info'">{{ testcase.status }}</el-tag>
        </div>
      </template>
      <el-row :gutter="24">
        <el-col :span="12">
          <el-descriptions :column="1" border size="default">
            <el-descriptions-item :label="t('caseDetail.caseId')">
              <el-tag type="primary">{{ testcase.test_id }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('cases.formTestType')">{{ testcase.test_type }}</el-descriptions-item>
            <el-descriptions-item :label="t('caseDetail.testMethod')">{{ testcase.test_method }}</el-descriptions-item>
            <el-descriptions-item :label="t('cases.priority')">
              <el-tag :type="priorityMap[testcase.priority] || 'info'">{{ testcase.priority }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('caseDetail.module')">{{ testcase.module || '-' }}</el-descriptions-item>
            <el-descriptions-item :label="t('common.createdAt')">{{ testcase.created_at || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-col>
        <el-col :span="12">
          <el-descriptions :column="1" border size="default">
            <el-descriptions-item :label="t('cases.colPrecondition')">
              <div class="text-block">{{ testcase.preconditions || t('caseDetail.none') }}</div>
            </el-descriptions-item>
            <el-descriptions-item :label="t('cases.colSteps')">
              <div class="text-block">{{ testcase.test_steps || t('caseDetail.none') }}</div>
            </el-descriptions-item>
            <el-descriptions-item :label="t('cases.colExpected')">
              <div class="text-block">{{ testcase.expected_result || t('caseDetail.none') }}</div>
            </el-descriptions-item>
            <el-descriptions-item :label="t('caseDetail.actualResult')">
              <div class="text-block">{{ testcase.actual_result || t('caseDetail.pending') }}</div>
            </el-descriptions-item>
          </el-descriptions>
        </el-col>
      </el-row>
      <div v-if="testcase.description" class="description-section">
        <h4>{{ t('caseDetail.description') }}</h4>
        <p>{{ testcase.description }}</p>
      </div>
    </el-card>

    <!-- Version History -->
    <el-card v-if="testcase" class="versions-card">
      <template #header>
        <div class="card-header">
          <span class="card-title">{{ t('caseDetail.version.title') }}</span>
          <el-button :icon="Refresh" size="small" :loading="versionsLoading" @click="loadVersions">
            {{ t('caseDetail.version.refresh') }}
          </el-button>
        </div>
      </template>

      <div v-if="versionsLoading" class="versions-skeleton">
        <el-skeleton :rows="3" animated />
      </div>
      <el-alert
        v-else-if="versionsError"
        :title="versionsError"
        type="error"
        :closable="false"
        show-icon
      />
      <el-empty v-else-if="versions.length === 0" :description="t('caseDetail.version.empty')" />
      <el-table v-else :data="versions" row-key="id" size="small" border>
        <el-table-column :label="t('caseDetail.version.colVersion')" width="90" align="center">
          <template #default="{ row }">
            <el-tag effect="plain">v{{ row.version }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('caseDetail.version.colAction')" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="actionType(row.action)" effect="light">{{ actionText(row.action) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('caseDetail.version.colChangedBy')" width="130">
          <template #default="{ row }">{{ row.changed_by || '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('caseDetail.version.colChangedAt')" width="170">
          <template #default="{ row }">{{ formatDateTime(row.changed_at) }}</template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" min-width="190" align="center">
          <template #default="{ row }">
            <el-button link type="primary" @click="openSnapshot(row)">
              {{ t('caseDetail.version.view') }}
            </el-button>
            <el-button link type="primary" @click="openCompare(row)">
              {{ t('caseDetail.version.compare') }}
            </el-button>
            <el-button
              link
              type="warning"
              :loading="rollbackingVersion === row.version"
              @click="rollbackVersion(row)"
            >
              {{ t('caseDetail.version.rollback') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Snapshot Drawer -->
    <el-drawer v-model="snapshotVisible" size="560px" :title="snapshotTitle">
      <el-skeleton v-if="snapshotLoading" :rows="6" animated />
      <el-descriptions v-else-if="snapshot?.snapshot" :column="1" border>
        <el-descriptions-item
          v-for="item in SNAPSHOT_FIELDS"
          :key="item.field"
          :label="fieldLabel(item.labelKey)"
        >
          <div class="text-block">
            {{ formatSnapshotValue(snapshot.snapshot?.[item.field]) || t('caseDetail.none') }}
          </div>
        </el-descriptions-item>
      </el-descriptions>
    </el-drawer>

    <!-- Compare Dialog -->
    <el-dialog v-model="compareVisible" :title="t('caseDetail.version.compareTitle')" width="860px">
      <div class="compare-controls">
        <el-select v-model="compareForm.left" class="compare-select">
          <el-option
            v-for="option in compareOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <span class="compare-arrow">→</span>
        <el-select v-model="compareForm.right" class="compare-select">
          <el-option
            v-for="option in compareOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-button type="primary" :loading="compareLoading" @click="runCompare">
          {{ t('caseDetail.version.compare') }}
        </el-button>
      </div>

      <el-skeleton v-if="compareLoading" :rows="4" animated />
      <el-empty
        v-else-if="compareChanged.length === 0"
        :description="t('caseDetail.version.noDiff')"
      />
      <el-table v-else :data="compareChanged" size="small" border row-key="field">
        <el-table-column :label="t('caseDetail.version.colField')" width="130">
          <template #default="{ row }">{{ fieldLabel(row.labelKey) }}</template>
        </el-table-column>
        <el-table-column :label="t('caseDetail.version.colBefore')" min-width="240">
          <template #default="{ row }">
            <div class="text-block diff-cell">{{ row.before || '-' }}</div>
          </template>
        </el-table-column>
        <el-table-column :label="t('caseDetail.version.colAfter')" min-width="240">
          <template #default="{ row }">
            <div class="text-block diff-cell">{{ row.after || '-' }}</div>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<style scoped>
.testcase-detail {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.header {
  margin-bottom: 20px;
}

.detail-skeleton {
  background: rgba(15, 24, 39, 0.7);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  padding: 32px;
  box-shadow: var(--rt-shadow-md);
}

.detail-card {
  border-radius: var(--rt-radius-md);
}

.versions-card {
  margin-top: 20px;
  border-radius: 12px;
}

.versions-skeleton {
  padding: 8px 0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--rt-text);
}

.text-block {
  white-space: pre-wrap;
  line-height: 1.6;
  color: var(--rt-text-2);
  font-size: 14px;
}

.description-section {
  margin-top: 24px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.045);
  border-radius: 10px;
}

.description-section h4 {
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text);
  margin: 0 0 10px 0;
}

.description-section p {
  font-size: 14px;
  color: var(--rt-text-2);
  line-height: 1.6;
  margin: 0;
}

.compare-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.compare-select {
  width: 220px;
}

.compare-arrow {
  color: var(--el-text-color-secondary);
}

.diff-cell {
  max-height: 160px;
  overflow: auto;
}

/* ===== Content Entrance Animation ===== */
.detail-card {
  animation: detail-fade-in 0.35s ease both;
}
@keyframes detail-fade-in {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

.description-section {
  transition: background 0.2s ease, transform 0.2s ease;
}
.description-section:hover {
  background: rgba(255, 255, 255, 0.045);
  transform: translateY(-1px);
}
</style>
