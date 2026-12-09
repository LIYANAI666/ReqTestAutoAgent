<script setup lang="ts">
/**
 * 自动化用例
 *
 * 这里放的是「从功能用例里筛出来、并转化好的自动化用例」。
 * 产物是结构化步骤（动作 / 目标 / 定位器 / 输入 / 断言），不是脚本：
 * 定位器需要测试同学补齐，补齐后标记为「就绪」即可交给自动化框架。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Warning } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import {
  automationApi,
  type AutomationCase,
  type AutomationStatus,
  type AutomationStep,
  type AutomationSummary
} from '@/api/automation'
import { projectApi } from '@/api/project'
import { versionApi, type ProjectVersion } from '@/api/version'
import { formatDateTime } from '@/utils/format'
import { t } from '@/i18n'

const projects = ref<Array<{ project_id: string; name: string }>>([])
const versions = ref<ProjectVersion[]>([])
const projectId = ref('')
const versionId = ref('')
const statusFilter = ref<'' | AutomationStatus>('')

const items = ref<AutomationCase[]>([])
const summary = ref<AutomationSummary | null>(null)
const loading = ref(false)
const loadError = ref('')
const syncing = ref(false)

const detailVisible = ref(false)
const detail = ref<AutomationCase | null>(null)
const detailSteps = ref<AutomationStep[]>([])
const saving = ref(false)
const detailForm = reactive({ status: 'draft' as AutomationStatus, framework: '', notes: '' })

function resolveError(error: unknown, fallback: string): string {
  const detailMessage = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detailMessage) return detailMessage
  return (error as { message?: string })?.message || fallback
}

async function loadProjects() {
  try {
    const response = await projectApi.getList()
    projects.value = (response.items ?? []).map((item) => ({
      project_id: item.project_id,
      name: item.name
    }))
  } catch {
    projects.value = []
  }
}

async function loadVersions() {
  if (!projectId.value) {
    versions.value = []
    versionId.value = ''
    return
  }
  try {
    const result = await versionApi.list(projectId.value)
    versions.value = result.data.items
  } catch {
    versions.value = []
  }
}

async function loadAll() {
  loading.value = true
  loadError.value = ''
  try {
    const [list, stats] = await Promise.all([
      automationApi.list({
        project_id: projectId.value || undefined,
        version_id: versionId.value || undefined,
        status: statusFilter.value || undefined
      }),
      automationApi.summary({
        project_id: projectId.value || undefined,
        version_id: versionId.value || undefined
      })
    ])
    items.value = list.items
    summary.value = stats
  } catch (error) {
    items.value = []
    loadError.value = resolveError(error, t('automation.loadError'))
  } finally {
    loading.value = false
  }
}

async function onProjectChange() {
  versionId.value = ''
  await loadVersions()
  await loadAll()
}

function statusMeta(status: AutomationStatus) {
  const map: Record<AutomationStatus, string> = {
    draft: t('automation.status.draft'),
    ready: t('automation.status.ready'),
    disabled: t('automation.status.disabled')
  }
  return map[status]
}

const locatorTotal = computed(() => items.value.reduce((sum, item) => sum + (item.needs_locator || 0), 0))
const driftTotal = computed(() => items.value.filter((item) => item.needs_update).length)

function openDetail(row: AutomationCase) {
  detail.value = row
  detailSteps.value = (row.steps ?? []).map((step) => ({ ...step }))
  detailForm.status = row.status
  detailForm.framework = row.framework
  detailForm.notes = row.notes ?? ''
  detailVisible.value = true
}

async function saveDetail() {
  if (!detail.value) return
  saving.value = true
  try {
    const updated = await automationApi.update(detail.value.auto_id, {
      status: detailForm.status,
      framework: detailForm.framework,
      notes: detailForm.notes,
      steps: detailSteps.value
    })
    detail.value = updated
    detailSteps.value = (updated.steps ?? []).map((step) => ({ ...step }))
    detailForm.status = updated.status
    ElMessage.success(t('automation.saved'))
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('automation.saveError')))
  } finally {
    saving.value = false
  }
}

async function syncOne(row: AutomationCase) {
  try {
    const result = await automationApi.sync(row.auto_id)
    ElMessage.success(t('automation.synced', { count: result.restored_selectors }))
    if (detail.value?.auto_id === row.auto_id) {
      detail.value = result.automation
      detailSteps.value = (result.automation.steps ?? []).map((step) => ({ ...step }))
    }
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('automation.syncError')))
  }
}

async function checkDrift() {
  syncing.value = true
  try {
    const result = await automationApi.checkDrift()
    if (result.drifted.length) {
      ElMessage.warning(t('automation.driftFound', { count: result.drifted.length }))
    } else {
      ElMessage.success(t('automation.driftNone'))
    }
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('automation.syncError')))
  } finally {
    syncing.value = false
  }
}

async function removeOne(row: AutomationCase) {
  try {
    await ElMessageBox.confirm(
      t('automation.removeConfirm', { id: row.auto_id }),
      t('common.tip'),
      { type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await automationApi.remove(row.auto_id)
    ElMessage.success(t('automation.removed'))
    if (detail.value?.auto_id === row.auto_id) detailVisible.value = false
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('automation.removeError')))
  }
}

onMounted(async () => {
  await loadProjects()
  await loadAll()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.automation')" :description="t('automation.desc')">
      <template #actions>
        <el-button :loading="syncing" @click="checkDrift">
          <el-icon class="btn-icon"><Warning /></el-icon>{{ t('automation.checkDrift') }}
        </el-button>
        <el-button @click="loadAll">
          <el-icon class="btn-icon"><Refresh /></el-icon>{{ t('automation.refresh') }}
        </el-button>
      </template>
    </PageHeader>

    <div class="stat-grid">
      <div class="stat-card">
        <span class="stat-card__value">{{ summary?.assessment.total ?? '—' }}</span>
        <span class="stat-card__label">{{ t('automation.statCandidates') }}</span>
      </div>
      <div class="stat-card is-high">
        <span class="stat-card__value">{{ summary?.assessment.high ?? '—' }}</span>
        <span class="stat-card__label">{{ t('automation.statHigh') }}</span>
      </div>
      <div class="stat-card">
        <span class="stat-card__value">{{ summary?.automation.total ?? '—' }}</span>
        <span class="stat-card__label">{{ t('automation.statConverted') }}</span>
      </div>
      <div class="stat-card">
        <span class="stat-card__value">{{ summary?.automation.ready ?? '—' }}</span>
        <span class="stat-card__label">{{ t('automation.statReady') }}</span>
      </div>
      <div class="stat-card is-warning">
        <span class="stat-card__value">{{ locatorTotal }}</span>
        <span class="stat-card__label">{{ t('automation.statLocator') }}</span>
      </div>
      <div class="stat-card is-danger">
        <span class="stat-card__value">{{ driftTotal }}</span>
        <span class="stat-card__label">{{ t('automation.statDrift') }}</span>
      </div>
    </div>

    <AppCard flush>
      <div class="filters">
        <el-select
          v-model="projectId"
          class="filters__item"
          :placeholder="t('common.project')"
          clearable
          @change="onProjectChange"
        >
          <el-option v-for="item in projects" :key="item.project_id" :label="item.name" :value="item.project_id" />
        </el-select>
        <el-select
          v-model="versionId"
          class="filters__item"
          :placeholder="t('common.version')"
          clearable
          :disabled="!projectId"
          @change="loadAll"
        >
          <el-option v-for="item in versions" :key="item.version_id" :label="item.name" :value="item.version_id" />
        </el-select>
        <el-select v-model="statusFilter" class="filters__item filters__item--sm" :placeholder="t('common.status')" clearable @change="loadAll">
          <el-option :label="t('automation.status.draft')" value="draft" />
          <el-option :label="t('automation.status.ready')" value="ready" />
          <el-option :label="t('automation.status.disabled')" value="disabled" />
        </el-select>
      </div>

      <LoadingState v-if="loading" variant="skeleton" :rows="6" />
      <ErrorState v-else-if="loadError" :message="loadError" show-retry @retry="loadAll" />
      <EmptyState
        v-else-if="items.length === 0"
        :title="t('automation.empty')"
        :description="t('automation.emptyDesc')"
      />

      <el-table v-else :data="items" row-key="auto_id" border @row-click="openDetail">
        <el-table-column :label="t('automation.colId')" width="104">
          <template #default="{ row }">{{ row.auto_id }}</template>
        </el-table-column>
        <el-table-column :label="t('automation.colTitle')" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.title }}
            <span v-if="row.needs_update" class="drift-flag">{{ t('automation.needsSync') }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('automation.colSource')" width="150">
          <template #default="{ row }">{{ row.source_test_id }} · v{{ row.source_case_version }}</template>
        </el-table-column>
        <el-table-column :label="t('automation.colScore')" width="100" align="center">
          <template #default="{ row }">
            <span class="score-badge" :class="`is-${row.fitness_level}`">{{ row.fitness_score }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('automation.colStatus')" width="98" align="center">
          <template #default="{ row }">
            <span class="status-pill" :class="`is-${row.status}`">{{ statusMeta(row.status) }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('automation.colLocator')" width="110" align="center">
          <template #default="{ row }">
            <span :class="{ 'is-warning-text': row.needs_locator > 0 }">{{ row.needs_locator }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('automation.colUpdated')" width="160">
          <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openDetail(row)">{{ t('common.view') }}</el-button>
            <el-button v-if="row.needs_update" link type="warning" @click.stop="syncOne(row)">
              {{ t('automation.sync') }}
            </el-button>
            <el-button link type="danger" @click.stop="removeOne(row)">{{ t('automation.revoke') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </AppCard>

    <el-drawer v-model="detailVisible" :title="detail?.auto_id || t('automation.detail')" size="720px">
      <template v-if="detail">
        <h3 class="detail-title">{{ detail.title }}</h3>

        <div class="detail-meta">
          <span>{{ t('automation.colSource') }}：{{ detail.source_test_id }}</span>
          <span>{{ t('automation.colScore') }}：{{ detail.fitness_score }}</span>
          <span>{{ t('automation.colLocator') }}：{{ detail.needs_locator }}</span>
          <span>{{ t('common.updatedAt') }}：{{ formatDateTime(detail.updated_at) }}</span>
        </div>

        <p v-if="detail.needs_update" class="drift-banner">{{ detail.update_reason || t('automation.needsSync') }}</p>

        <div class="detail-form">
          <el-select v-model="detailForm.status" class="detail-form__item" :placeholder="t('common.status')">
            <el-option :label="t('automation.status.draft')" value="draft" />
            <el-option :label="t('automation.status.ready')" value="ready" />
            <el-option :label="t('automation.status.disabled')" value="disabled" />
          </el-select>
          <el-input v-model="detailForm.framework" class="detail-form__item" :placeholder="t('automation.framework')" />
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('automation.preconditions') }}</p>
          <ul v-if="detail.preconditions.length" class="detail-list">
            <li v-for="(line, index) in detail.preconditions" :key="index">{{ line }}</li>
          </ul>
          <p v-else class="detail-empty">-</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">
            {{ t('automation.steps') }}
            <span class="detail-block__hint">{{ t('automation.stepsHint') }}</span>
          </p>
          <el-table :data="detailSteps" size="small" border class="step-table">
            <el-table-column :label="t('automation.stepNo')" width="56" align="center">
              <template #default="{ row }">{{ row.step_number }}</template>
            </el-table-column>
            <el-table-column :label="t('automation.stepAction')" width="96">
              <template #default="{ row }">
                <span class="action-pill">{{ row.action }}</span>
              </template>
            </el-table-column>
            <el-table-column :label="t('automation.stepTarget')" min-width="140" show-overflow-tooltip>
              <template #default="{ row }">{{ row.target || '-' }}</template>
            </el-table-column>
            <el-table-column :label="t('automation.stepSelector')" min-width="170">
              <template #default="{ row }">
                <el-input v-model="row.selector" size="small" :placeholder="t('automation.selectorPlaceholder')" />
              </template>
            </el-table-column>
            <el-table-column :label="t('automation.stepValue')" min-width="120">
              <template #default="{ row }">
                <span>{{ row.value || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column :label="t('automation.stepAssertion')" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.assertion || '-' }}</template>
            </el-table-column>
          </el-table>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('automation.assertions') }}</p>
          <ul v-if="detail.assertions.length" class="detail-list">
            <li v-for="(line, index) in detail.assertions" :key="index">{{ line }}</li>
          </ul>
          <p v-else class="detail-empty">-</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('automation.notes') }}</p>
          <el-input v-model="detailForm.notes" type="textarea" :rows="2" />
        </div>

        <div class="detail-actions">
          <el-button type="primary" :loading="saving" @click="saveDetail">{{ t('common.save') }}</el-button>
          <el-button @click="syncOne(detail)">{{ t('automation.sync') }}</el-button>
          <el-button type="danger" plain @click="removeOne(detail)">{{ t('automation.revoke') }}</el-button>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--rt-border);
  border-radius: 12px;
  background: var(--rt-surface);
}

.stat-card__value {
  font-size: 24px;
  font-weight: 600;
  color: var(--rt-text);
}

.stat-card__label {
  font-size: 12px;
  color: var(--rt-text-3);
}

.stat-card.is-high .stat-card__value {
  color: var(--rt-success);
}

.stat-card.is-warning .stat-card__value {
  color: var(--rt-warning);
}

.stat-card.is-danger .stat-card__value {
  color: var(--rt-danger);
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--rt-divider);
}

.filters__item {
  width: 180px;
}

.filters__item--sm {
  width: 140px;
}

.score-badge {
  display: inline-block;
  min-width: 34px;
  padding: 0 8px;
  font-size: 12px;
  line-height: 20px;
  border-radius: 999px;
  border: 1px solid transparent;
}

.score-badge.is-high {
  background: var(--rt-success-soft);
  color: var(--rt-success);
  border-color: var(--rt-success-border);
}

.score-badge.is-medium {
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
  border-color: var(--rt-warning-border);
}

.score-badge.is-low,
.score-badge.is-unsuitable {
  background: var(--rt-surface-muted);
  color: var(--rt-text-3);
  border-color: var(--rt-border);
}

.status-pill {
  font-size: 12px;
}

.status-pill.is-draft {
  color: var(--rt-text-3);
}

.status-pill.is-ready {
  color: var(--rt-success);
}

.status-pill.is-disabled {
  color: var(--rt-danger);
}

.drift-flag {
  margin-left: 6px;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  border-radius: 999px;
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
  border: 1px solid var(--rt-warning-border);
}

.drift-banner {
  margin: 0 0 12px;
  padding: 8px 12px;
  font-size: 12px;
  border-radius: 8px;
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
  border: 1px solid var(--rt-warning-border);
}

.is-warning-text {
  color: var(--rt-warning);
}

.detail-title {
  margin: 0 0 10px;
  font-size: 16px;
  color: var(--rt-text);
}

.detail-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  margin-bottom: 16px;
  font-size: 12px;
  color: var(--rt-text-3);
}

.detail-form {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.detail-form__item {
  flex: 1;
}

.detail-block {
  margin-bottom: 18px;
}

.detail-block__label {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text-2);
}

.detail-block__hint {
  margin-left: 8px;
  font-size: 11px;
  font-weight: 400;
  color: var(--rt-text-3);
}

.detail-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--rt-text-2);
}

.detail-empty {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text-3);
}

.action-pill {
  font-family: var(--rt-font-mono, monospace);
  font-size: 12px;
  color: var(--rt-primary-light);
}

.step-table {
  width: 100%;
}

.detail-actions {
  display: flex;
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--rt-divider);
}
</style>
