<script setup lang="ts">
/**
 * 测试执行面板
 * 数据源：/testcases/runs（批次）、/testcases/executions（执行明细）
 * 能力：新建批次、查看批次明细、录入执行结果、结束批次
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Finished, Download, Plus, Refresh, Upload } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { runApi, suiteApi, testcaseApi } from '@/api/testcase'
import type { TestRun, TestRunDetail, TestSuite } from '@/types'
import { formatDateTime } from '@/utils/format'
import { downloadCsv } from '@/utils/csv'
import { t } from '@/i18n'

type ResultStatus = 'passed' | 'failed' | 'blocked'

const route = useRoute()
/** 从项目详情进入时带上版本，只显示该版本的执行批次 */
const projectId = typeof route.query.project_id === 'string' ? route.query.project_id : ''
const versionId = typeof route.query.version_id === 'string' ? route.query.version_id : ''

const RESULT_OPTIONS: ResultStatus[] = ['passed', 'failed', 'blocked']

const runs = ref<TestRun[]>([])
const loading = ref(false)
const loadError = ref('')

const suites = ref<TestSuite[]>([])
const cases = ref<Array<{ test_id: string; title: string }>>([])

const createVisible = ref(false)
const creating = ref(false)
const createForm = reactive({ suite_id: '', environment: '', executor: '' })

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<TestRunDetail | null>(null)
const resultSaving = ref(false)
const resultForm = reactive({
  test_id: '',
  status: 'passed' as ResultStatus,
  actual_result: '',
  error_message: '',
  execution_time: undefined as number | undefined
})

const currentRun = computed(() => detail.value)
const canFinish = computed(
  () => !!currentRun.value && currentRun.value.status !== 'completed'
)

const fileInput = ref<HTMLInputElement | null>(null)
const importing = ref(false)

function resolveError(error: unknown, fallback: string): string {
  const detailMessage = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detailMessage) return detailMessage
  const message = (error as { message?: string })?.message
  return message || fallback
}

function statusText(status: string): string {
  return t(`testRuns.status.${status}`)
}

function statusType(status: string): 'primary' | 'success' | 'warning' | 'info' | 'danger' {
  if (status === 'completed') return 'success'
  if (status === 'in_progress') return 'primary'
  if (status === 'failed') return 'danger'
  if (status === 'blocked') return 'warning'
  return 'info'
}

function passRate(run: TestRun): string {
  if (!run.total_cases) return '-'
  return `${Math.round((run.passed_count / run.total_cases) * 100)}%`
}

function formatDuration(seconds?: number | null): string {
  if (seconds === null || seconds === undefined) return '-'
  const total = Math.round(seconds)
  const minutes = Math.floor(total / 60)
  const rest = total % 60
  return `${minutes}m ${String(rest).padStart(2, '0')}s`
}

/* ===== 加载 ===== */
async function loadRuns() {
  loading.value = true
  loadError.value = ''
  try {
    runs.value = await runApi.getList({ version_id: versionId || undefined })
  } catch (error) {
    runs.value = []
    loadError.value = resolveError(error, t('testRuns.loadFailed'))
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    suites.value = await suiteApi.getList()
  } catch {
    suites.value = []
  }
  try {
    // 后端 page_size 上限为 100，超出会返回 422
    const response = await testcaseApi.getLibraryList({ page: 1, page_size: 100 })
    cases.value = (response.items ?? []).map((item) => ({
      test_id: item.test_id,
      title: item.title
    }))
  } catch {
    cases.value = []
  }
}

/* ===== 新建批次 ===== */
function openCreate() {
  createForm.suite_id = suites.value[0]?.suite_id ?? ''
  createForm.environment = ''
  createForm.executor = ''
  createVisible.value = true
}

async function submitCreate() {
  if (!createForm.suite_id) {
    ElMessage.warning(t('testRuns.validationSuite'))
    return
  }
  creating.value = true
  try {
    await runApi.create({
      suite_id: createForm.suite_id,
      environment: createForm.environment,
      executor: createForm.executor,
      project_id: projectId || undefined,
      version_id: versionId || undefined
    })
    ElMessage.success(t('testRuns.createSuccess'))
    createVisible.value = false
    await loadRuns()
  } catch (error) {
    ElMessage.error(resolveError(error, t('testRuns.createFailed')))
  } finally {
    creating.value = false
  }
}

/* ===== 批次详情 ===== */
async function openDetail(run: TestRun) {
  detailVisible.value = true
  detailLoading.value = true
  resultForm.test_id = ''
  resultForm.status = 'passed'
  resultForm.actual_result = ''
  resultForm.error_message = ''
  resultForm.execution_time = undefined
  try {
    detail.value = await runApi.getDetail(run.run_id)
  } catch (error) {
    detail.value = null
    ElMessage.error(resolveError(error, t('testRuns.detailLoadFailed')))
  } finally {
    detailLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  const runId = detail.value.run_id
  detail.value = await runApi.getDetail(runId)
}

async function submitResult() {
  if (!detail.value) return
  if (!resultForm.test_id) {
    ElMessage.warning(t('testRuns.validationCase'))
    return
  }
  resultSaving.value = true
  try {
    await runApi.createExecution({
      test_id: resultForm.test_id,
      run_id: detail.value.run_id,
      status: resultForm.status,
      actual_result: resultForm.actual_result,
      error_message: resultForm.error_message,
      execution_time: resultForm.execution_time
    })
    ElMessage.success(t('testRuns.recordSuccess'))
    resultForm.test_id = ''
    resultForm.actual_result = ''
    resultForm.error_message = ''
    resultForm.execution_time = undefined
    await Promise.all([refreshDetail(), loadRuns()])
  } catch (error) {
    ElMessage.error(resolveError(error, t('testRuns.recordFailed')))
  } finally {
    resultSaving.value = false
  }
}

async function finishRun() {
  if (!detail.value) return
  try {
    await ElMessageBox.confirm(t('testRuns.finishConfirm'), t('testRuns.finish'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await runApi.finish(detail.value.run_id)
    ElMessage.success(t('testRuns.finished'))
    await Promise.all([refreshDetail(), loadRuns()])
  } catch (error) {
    ElMessage.error(resolveError(error, t('testRuns.finishFailed')))
  }
}

function todayStamp(): string {
  return new Date().toISOString().slice(0, 10)
}

/** 导出批次汇总报表 */
function exportRuns() {
  if (runs.value.length === 0) {
    ElMessage.warning(t('testRuns.exportEmpty'))
    return
  }
  const rows: string[][] = [
    [
      t('testRuns.runId'),
      t('testRuns.suite'),
      t('testRuns.environment'),
      t('testRuns.executor'),
      t('testRuns.status'),
      t('testRuns.total'),
      t('testRuns.passed'),
      t('testRuns.failed'),
      t('testRuns.blocked'),
      t('testRuns.passRate'),
      t('testRuns.startTime'),
      t('testRuns.endTime')
    ],
    ...runs.value.map((run) => [
      run.run_id,
      run.suite_id || '',
      run.environment || '',
      run.executor || '',
      statusText(run.status),
      String(run.total_cases ?? 0),
      String(run.passed_count ?? 0),
      String(run.failed_count ?? 0),
      String(run.blocked_count ?? 0),
      passRate(run),
      formatDateTime(run.start_time),
      formatDateTime(run.end_time)
    ])
  ]
  downloadCsv(`test-runs-${todayStamp()}.csv`, rows)
  ElMessage.success(t('testRuns.exported', { count: runs.value.length }))
}

/** 导出当前批次的执行明细 */
function exportRunDetail() {
  if (!detail.value) return
  const executions = detail.value.executions
  if (executions.length === 0) {
    ElMessage.warning(t('testRuns.exportEmpty'))
    return
  }
  const rows: string[][] = [
    [
      t('testRuns.colCase'),
      t('testRuns.result'),
      t('testRuns.actualResult'),
      t('testRuns.errorMessage'),
      t('testRuns.executionTime'),
      t('testRuns.executedAt'),
      t('testRuns.executor')
    ],
    ...executions.map((item) => [
      item.test_id,
      statusText(item.status),
      item.actual_result || '',
      item.error_message || '',
      item.execution_time === null || item.execution_time === undefined
        ? ''
        : String(item.execution_time),
      formatDateTime(item.executed_at),
      item.executor || ''
    ])
  ]
  downloadCsv(`test-run-${detail.value.run_id}-${todayStamp()}.csv`, rows)
  ElMessage.success(t('testRuns.exported', { count: executions.length }))
}

function triggerImport() {
  fileInput.value?.click()
}

/** 导入 JUnit XML：后端按 test_id 精确匹配，重复用例覆盖旧记录 */
async function handleImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !detail.value) return

  importing.value = true
  try {
    const result = await runApi.importJunit(detail.value.run_id, file)
    ElMessage.success(
      t('testRuns.imported', {
        matched: result.matched,
        passed: result.passed,
        failed: result.failed,
        blocked: result.blocked
      })
    )
    if (result.unmatched > 0) {
      ElMessage.warning(t('testRuns.importUnmatched', { count: result.unmatched }))
    }
    await Promise.all([refreshDetail(), loadRuns()])
  } catch (error) {
    ElMessage.error(resolveError(error, t('testRuns.importFailed')))
  } finally {
    importing.value = false
  }
}

onMounted(() => {
  loadRuns()
  loadOptions()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.testRuns')" :description="t('testRuns.desc')">
      <template #actions>
        <el-button @click="loadRuns">
          <el-icon class="btn-icon"><Refresh /></el-icon>{{ t('testRuns.refresh') }}
        </el-button>
        <el-button :disabled="runs.length === 0" @click="exportRuns">
          <el-icon class="btn-icon"><Download /></el-icon>{{ t('testRuns.exportRuns') }}
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon class="btn-icon"><Plus /></el-icon>{{ t('testRuns.newRun') }}
        </el-button>
      </template>
    </PageHeader>

    <AppCard flush>
      <LoadingState v-if="loading" variant="skeleton" :rows="6" />

      <ErrorState v-else-if="loadError" :message="loadError" show-retry @retry="loadRuns" />

      <EmptyState
        v-else-if="runs.length === 0"
        :title="t('testRuns.empty')"
        :description="t('testRuns.emptyDesc')"
      >
        <el-button type="primary" @click="openCreate">{{ t('testRuns.newRun') }}</el-button>
      </EmptyState>

      <el-table v-else :data="runs" row-key="run_id" border>
        <el-table-column prop="run_id" :label="t('testRuns.runId')" width="130" />
        <el-table-column prop="suite_id" :label="t('testRuns.suite')" width="130" />
        <el-table-column :label="t('testRuns.environment')" width="120">
          <template #default="{ row }">{{ row.environment || '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('testRuns.executor')" width="120">
          <template #default="{ row }">{{ row.executor || '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('testRuns.status')" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="light">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('testRuns.progress')" width="170" align="center">
          <template #default="{ row }">
            <span class="run-progress">
              {{ row.passed_count }}/{{ row.total_cases }}
              <em v-if="row.failed_count">· {{ t('testRuns.failed') }} {{ row.failed_count }}</em>
            </span>
          </template>
        </el-table-column>
        <el-table-column :label="t('testRuns.passRate')" width="100" align="center">
          <template #default="{ row }">{{ passRate(row) }}</template>
        </el-table-column>
        <el-table-column :label="t('testRuns.startTime')" width="170">
          <template #default="{ row }">{{ formatDateTime(row.start_time) }}</template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="140" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">{{ t('testRuns.detail') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </AppCard>

    <el-dialog v-model="createVisible" :title="t('testRuns.createTitle')" width="480px">
      <el-form label-width="96px">
        <el-form-item :label="t('testRuns.suite')" required>
          <el-select v-model="createForm.suite_id" class="w-full" :placeholder="t('testRuns.selectSuite')">
            <el-option
              v-for="suite in suites"
              :key="suite.suite_id"
              :label="`${suite.name}（${suite.suite_id}）`"
              :value="suite.suite_id"
            />
          </el-select>
          <p v-if="suites.length === 0" class="form-hint">{{ t('testRuns.noSuite') }}</p>
        </el-form-item>
        <el-form-item :label="t('testRuns.environment')">
          <el-input v-model="createForm.environment" :placeholder="t('testRuns.environmentPlaceholder')" />
        </el-form-item>
        <el-form-item :label="t('testRuns.executor')">
          <el-input v-model="createForm.executor" :placeholder="t('testRuns.executorPlaceholder')" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">
          {{ t('common.confirm') }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="detailVisible" size="720px" :title="t('testRuns.detailTitle')">
      <LoadingState v-if="detailLoading" variant="skeleton" :rows="5" />

      <template v-else-if="detail">
        <input
          ref="fileInput"
          class="hidden-input"
          type="file"
          accept=".xml,application/xml,text/xml"
          @change="handleImportFile"
        />
        <div class="run-summary">
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.runId') }}</span>
            <span class="run-summary__value">{{ detail.run_id }}</span>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.status') }}</span>
            <el-tag :type="statusType(detail.status)" effect="light">{{ statusText(detail.status) }}</el-tag>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.total') }}</span>
            <span class="run-summary__value">{{ detail.total_cases }}</span>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.passed') }}</span>
            <span class="run-summary__value">{{ detail.passed_count }}</span>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.failed') }}</span>
            <span class="run-summary__value">{{ detail.failed_count }}</span>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.blocked') }}</span>
            <span class="run-summary__value">{{ detail.blocked_count ?? 0 }}</span>
          </div>
          <div class="run-summary__item">
            <span class="run-summary__label">{{ t('testRuns.duration') }}</span>
            <span class="run-summary__value">{{ formatDuration(detail.duration) }}</span>
          </div>
          <div class="run-summary__item run-summary__actions">
            <el-button :loading="importing" plain @click="triggerImport">
              <el-icon class="btn-icon"><Upload /></el-icon>{{ t('testRuns.importJunit') }}
            </el-button>
            <el-button plain @click="exportRunDetail">
              <el-icon class="btn-icon"><Download /></el-icon>{{ t('testRuns.exportDetail') }}
            </el-button>
            <el-button :disabled="!canFinish" type="primary" plain @click="finishRun">
              <el-icon class="btn-icon"><Finished /></el-icon>{{ t('testRuns.finish') }}
            </el-button>
          </div>
        </div>

        <h3 class="section-title">{{ t('testRuns.executions') }}</h3>
        <EmptyState
          v-if="detail.executions.length === 0"
          :title="t('testRuns.noExecutions')"
          :description="t('testRuns.noExecutionsDesc')"
        />
        <el-table v-else :data="detail.executions" row-key="execution_id" border size="small">
          <el-table-column prop="test_id" :label="t('testRuns.colCase')" width="130" />
          <el-table-column :label="t('testRuns.result')" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" effect="light">{{ statusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column :label="t('testRuns.actualResult')" min-width="160" show-overflow-tooltip>
            <template #default="{ row }">{{ row.actual_result || '-' }}</template>
          </el-table-column>
          <el-table-column :label="t('testRuns.errorMessage')" min-width="140" show-overflow-tooltip>
            <template #default="{ row }">{{ row.error_message || '-' }}</template>
          </el-table-column>
          <el-table-column :label="t('testRuns.executionTime')" width="110" align="center">
            <template #default="{ row }">
              {{ row.execution_time === null || row.execution_time === undefined ? '-' : `${row.execution_time}s` }}
            </template>
          </el-table-column>
          <el-table-column :label="t('testRuns.executedAt')" width="170">
            <template #default="{ row }">{{ formatDateTime(row.executed_at) }}</template>
          </el-table-column>
        </el-table>

        <template v-if="canFinish">
          <h3 class="section-title">{{ t('testRuns.resultTitle') }}</h3>
          <el-form label-width="96px" class="result-form">
            <el-form-item :label="t('testRuns.case')" required>
              <el-select
                v-model="resultForm.test_id"
                class="w-full"
                filterable
                :placeholder="t('testRuns.selectCase')"
              >
                <el-option
                  v-for="item in cases"
                  :key="item.test_id"
                  :label="`${item.test_id} ${item.title}`"
                  :value="item.test_id"
                />
              </el-select>
              <p v-if="cases.length === 0" class="form-hint">{{ t('testRuns.noCases') }}</p>
            </el-form-item>
            <el-form-item :label="t('testRuns.result')" required>
              <el-radio-group v-model="resultForm.status">
                <el-radio-button v-for="option in RESULT_OPTIONS" :key="option" :value="option">
                  {{ statusText(option) }}
                </el-radio-button>
              </el-radio-group>
            </el-form-item>
            <el-form-item :label="t('testRuns.actualResult')">
              <el-input v-model="resultForm.actual_result" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item v-if="resultForm.status !== 'passed'" :label="t('testRuns.errorMessage')">
              <el-input v-model="resultForm.error_message" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item :label="t('testRuns.executionTime')">
              <el-input-number v-model="resultForm.execution_time" :min="0" :step="1" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="resultSaving" @click="submitResult">
                {{ t('testRuns.addResult') }}
              </el-button>
            </el-form-item>
          </el-form>
        </template>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.w-full {
  width: 100%;
}

.run-progress {
  font-variant-numeric: tabular-nums;
}

.run-progress em {
  font-style: normal;
  color: var(--el-color-danger);
  margin-left: 4px;
}

.form-hint {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.run-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 20px;
  padding: 14px 16px;
  margin-bottom: 18px;
  border-radius: var(--rt-radius-md, 10px);
  background: var(--el-fill-color-light);
}

.run-summary__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 76px;
}

.run-summary__label {
  font-size: 11.5px;
  color: var(--el-text-color-secondary);
}

.run-summary__value {
  font-size: 13.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.run-summary__actions {
  margin-left: auto;
  flex-direction: row;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.hidden-input {
  display: none;
}

.section-title {
  margin: 6px 0 10px;
  font-size: 14px;
  font-weight: 600;
}

.result-form {
  margin-top: 6px;
}
</style>
