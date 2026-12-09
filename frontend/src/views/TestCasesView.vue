<script setup lang="ts">
/**
 * 测试用例管理
 * 数据源：测试用例库 /testcases/library（保留现有业务接口）
 * 说明：用例库表没有「子功能」「测试结果」字段，这里以 tags 约定持久化：
 *   sub:<子功能>、result:<not_run|passed|failed|blocked>
 * 导入导出均为前端 CSV + 现有批量创建接口，不依赖后端新增能力。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Download, MagicStick, Plus, Search, Upload } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import BugCorrelationCard from '@/components/BugCorrelationCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import { testcaseApi, type TestCaseAudit } from '@/api/testcase'
import { automationApi, type AutomationCandidate, type AutomationLevel } from '@/api/automation'
import { projectApi } from '@/api/project'
import { versionApi, type ProjectVersion } from '@/api/version'
import { workflowApi, type AnalysisRecord } from '@/api/workflow'
import type { TestCase } from '@/types'
import { formatDateTime } from '@/utils/format'
import { downloadCsv } from '@/utils/csv'
import { t } from '@/i18n'

type LibraryCase = TestCase & { tags?: string[] | null }

const route = useRoute()

const SUB_PREFIX = 'sub:'
const RESULT_PREFIX = 'result:'
const RESULT_OPTIONS = ['not_run', 'passed', 'failed', 'blocked'] as const
const PRIORITY_OPTIONS = ['P0', 'P1', 'P2', 'P3']
/** 后端 TestCaseType / TestCaseStatus 枚举使用固定取值，不能随意传英文标识 */
const DEFAULT_TEST_TYPE = '功能测试'
const DEFAULT_TEST_METHOD = '场景法'
const DEFAULT_STATUS = 'generated'

const cases = ref<LibraryCase[]>([])
const loading = ref(false)
const loadError = ref('')

const projects = ref<Array<{ project_id: string; name: string }>>([])
const projectId = ref(typeof route.query.project_id === 'string' ? route.query.project_id : '')
const versions = ref<ProjectVersion[]>([])
const versionId = ref(typeof route.query.version_id === 'string' ? route.query.version_id : '')
const onlyReview = ref(false)

const keyword = ref('')
const filterMain = ref('')
const filterSub = ref('')
const filterPriority = ref('')
const filterResult = ref('')
const createdRange = ref<[string, string] | null>(null)
const page = ref(1)
const pageSize = 20
const selection = ref<LibraryCase[]>([])

/* ===== 自动化适配度（只读评估，勾选后才转化） ===== */
const assessments = ref<Record<string, AutomationCandidate>>({})
const automationLoading = ref(false)
const converting = ref(false)
const filterAutomation = ref<'' | AutomationLevel | 'converted'>('')
const AUTOMATION_LEVELS: AutomationLevel[] = ['high', 'medium', 'low', 'unsuitable']

/* ===== 工具 ===== */
function resolveError(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detail) return detail
  const message = (error as { message?: string })?.message
  return message || fallback
}

function tagValue(item: LibraryCase, prefix: string): string {
  const tags = item.tags ?? []
  const hit = tags.find((tag) => typeof tag === 'string' && tag.startsWith(prefix))
  return hit ? hit.slice(prefix.length) : ''
}

function withTag(tags: string[] | null | undefined, prefix: string, value: string): string[] {
  const rest = (tags ?? []).filter((tag) => !tag.startsWith(prefix))
  return value ? [...rest, `${prefix}${value}`] : rest
}

function caseResult(item: LibraryCase): string {
  const raw = (item.test_result ?? '').trim()
  const map: Record<string, string> = {
    '未执行': 'not_run',
    '通过': 'passed',
    '失败': 'failed',
    '阻塞': 'blocked',
    not_run: 'not_run',
    passed: 'passed',
    failed: 'failed',
    blocked: 'blocked'
  }
  return map[raw] || tagValue(item, RESULT_PREFIX) || 'not_run'
}

function caseSubFunction(item: LibraryCase): string {
  return item.sub_function || tagValue(item, SUB_PREFIX)
}

function toLines(value: unknown): string[] {
  if (!value) return []
  if (Array.isArray(value)) {
    return value.map((item) => {
      if (typeof item === 'string') return item
      if (item && typeof item === 'object') {
        const record = item as Record<string, unknown>
        const step = String(record.step ?? record.action ?? '')
        const expected = String(record.expected ?? record.expected_result ?? '')
        return expected ? `${step} => ${expected}` : step
      }
      return String(item)
    })
  }
  if (typeof value === 'string') {
    const text = value.trim()
    if (!text) return []
    if (text.startsWith('[')) {
      try {
        return toLines(JSON.parse(text))
      } catch {
        return text.split('\n')
      }
    }
    return text.split('\n')
  }
  return []
}

function summary(value: unknown, max = 40): string {
  const text = toLines(value).join(' / ')
  if (!text) return '-'
  return text.length > max ? `${text.slice(0, max)}…` : text
}

/* ===== 加载 ===== */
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

async function onProjectChange() {
  versionId.value = ''
  await loadVersions()
  await loadCases()
}

async function loadCases() {
  loading.value = true
  loadError.value = ''
  try {
    const collected: LibraryCase[] = []
    const size = 100
    for (let current = 1; current <= 10; current += 1) {
      const response = await testcaseApi.getLibraryList({
        page: current,
        page_size: size,
        project_id: projectId.value || undefined,
        version_id: versionId.value || undefined
      })
      const items = (response.items ?? []) as LibraryCase[]
      collected.push(...items)
      const total = Number(response.total ?? 0)
      if (items.length < size || collected.length >= total) break
    }
    cases.value = collected
    void loadAssessments()
  } catch (error) {
    cases.value = []
    loadError.value = resolveError(error, t('cases.loadError'))
  } finally {
    loading.value = false
  }
}

/**
 * 拉取自动化适配度。评估是只读的，不写库；失败不阻塞用例列表展示。
 */
async function loadAssessments() {
  if (!cases.value.length) {
    assessments.value = {}
    return
  }
  automationLoading.value = true
  try {
    const response = await automationApi.candidates({
      project_id: projectId.value || undefined,
      version_id: versionId.value || undefined
    })
    const map: Record<string, AutomationCandidate> = {}
    for (const item of response.items) map[item.test_id] = item
    assessments.value = map
  } catch {
    assessments.value = {}
  } finally {
    automationLoading.value = false
  }
}

function assessmentOf(item: LibraryCase | null): AutomationCandidate | null {
  if (!item) return null
  return assessments.value[item.test_id] ?? null
}

async function convertSelected(testIds?: string[]) {
  const targets = testIds?.length ? testIds : selection.value.map((item) => item.test_id)
  if (!targets.length) return
  converting.value = true
  try {
    const result = await automationApi.convert({ test_ids: targets })
    await loadAssessments()
    if (result.total) {
      ElMessage.success(t('automation.convertDone', { count: result.total }))
    }
    if (result.skipped.length) {
      ElMessage.warning(
        t('automation.convertSkipped', {
          count: result.skipped.length,
          reason: result.skipped[0].reason
        })
      )
    }
  } catch (error) {
    ElMessage.error(resolveError(error, t('automation.convertError')))
  } finally {
    converting.value = false
  }
}

/* ===== 筛选与分页 ===== */
const mainOptions = computed(() =>
  Array.from(new Set(cases.value.map((item) => item.module).filter(Boolean))).sort()
)

const subOptions = computed(() =>
  Array.from(new Set(cases.value.map((item) => caseSubFunction(item)).filter(Boolean))).sort()
)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return cases.value.filter((item) => {
    if (onlyReview.value && !item.needs_update) return false
    if (filterMain.value && item.module !== filterMain.value) return false
    if (filterSub.value && caseSubFunction(item) !== filterSub.value) return false
    if (filterPriority.value && item.priority !== filterPriority.value) return false
    if (filterResult.value && caseResult(item) !== filterResult.value) return false
    if (filterAutomation.value) {
      const entry = assessments.value[item.test_id]
      if (filterAutomation.value === 'converted') {
        if (!entry?.converted) return false
      } else if (!entry || entry.level !== filterAutomation.value) {
        return false
      }
    }
    if (createdRange.value) {
      const day = (item.created_at || '').slice(0, 10)
      if (day < createdRange.value[0] || day > createdRange.value[1]) return false
    }
    if (kw) {
      const haystack = [item.test_id, item.title, item.module, caseSubFunction(item)]
        .join(' ')
        .toLowerCase()
      if (!haystack.includes(kw)) return false
    }
    return true
  })
})

const paged = computed(() => {
  const start = (page.value - 1) * pageSize
  return filtered.value.slice(start, start + pageSize)
})

watch([keyword, filterMain, filterSub, filterPriority, filterResult, filterAutomation, createdRange], () => {
  page.value = 1
})

function resetFilters() {
  keyword.value = ''
  filterMain.value = ''
  filterSub.value = ''
  filterPriority.value = ''
  filterResult.value = ''
  filterAutomation.value = ''
  createdRange.value = null
}

function onSelectionChange(rows: LibraryCase[]) {
  selection.value = rows
}

/* ===== 详情 / 编辑 ===== */
const detailVisible = ref(false)
const detailCase = ref<LibraryCase | null>(null)
const historyItems = ref<TestCaseAudit[]>([])
const historyLoading = ref(false)

function openDetail(row: LibraryCase) {
  detailCase.value = row
  detailVisible.value = true
  historyItems.value = []
  void loadHistory(row.id)
}

async function loadHistory(id: number) {
  historyLoading.value = true
  try {
    const response = await testcaseApi.getHistory(id)
    historyItems.value = Array.isArray(response) ? response : []
  } catch {
    historyItems.value = []
  } finally {
    historyLoading.value = false
  }
}

const formVisible = ref(false)
const formSaving = ref(false)
const editingId = ref<number | null>(null)
const editingVersion = ref(1)
const form = reactive({
  title: '',
  module: '',
  subFunction: '',
  priority: 'P2',
  preconditions: '',
  steps: '',
  expected: '',
  result: 'not_run',
  testType: DEFAULT_TEST_TYPE
})

function resetForm() {
  form.title = ''
  form.module = filterMain.value || ''
  form.subFunction = ''
  form.priority = 'P2'
  form.preconditions = ''
  form.steps = ''
  form.expected = ''
  form.result = 'not_run'
  form.testType = DEFAULT_TEST_TYPE
}

function openCreate() {
  editingId.value = null
  editingVersion.value = 1
  resetForm()
  formVisible.value = true
}

function openEdit(row: LibraryCase) {
  editingId.value = row.id
  editingVersion.value = row.version || 1
  form.title = row.title || ''
  form.module = row.module || ''
  form.subFunction = caseSubFunction(row)
  form.priority = row.priority || 'P2'
  form.preconditions = toLines(row.preconditions).join('\n')
  form.steps = toLines(row.test_steps).join('\n')
  form.expected = row.expected_result || ''
  form.result = caseResult(row)
  form.testType = row.test_type || 'functional'
  formVisible.value = true
}

async function submitForm() {
  if (!form.title.trim()) {
    ElMessage.warning(t('cases.titleRequired'))
    return
  }
  formSaving.value = true
  const payload = {
    title: form.title.trim(),
    module: form.module.trim() || '未分类',
    priority: form.priority,
    preconditions: form.preconditions.trim(),
    test_steps: form.steps.trim(),
    expected_result: form.expected.trim(),
    test_type: form.testType,
    test_method: DEFAULT_TEST_METHOD,
    status: DEFAULT_STATUS,
    project_id: projectId.value || undefined,
    tags: withTag(withTag(null, SUB_PREFIX, form.subFunction.trim()), RESULT_PREFIX, form.result)
  }
  try {
    if (editingId.value) {
      await testcaseApi.updateLibrary(editingId.value, {
        ...payload,
        version: editingVersion.value
      })
      ElMessage.success(t('cases.saved'))
    } else {
      await testcaseApi.createLibrary(payload)
      ElMessage.success(t('cases.created'))
    }
    formVisible.value = false
    detailVisible.value = false
    await loadCases()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    formSaving.value = false
  }
}

/* ===== 删除 ===== */
async function removeCase(row: LibraryCase) {
  try {
    await ElMessageBox.confirm(t('cases.deleteConfirm'), t('cases.delete'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await testcaseApi.deleteLibrary(row.id)
    ElMessage.success(t('cases.deleted'))
    detailVisible.value = false
    await loadCases()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

async function removeSelected() {
  if (selection.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      t('cases.batchDeleteConfirm', { count: selection.value.length }),
      t('cases.batchDelete'),
      {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      }
    )
  } catch {
    return
  }
  try {
    await testcaseApi.batchDeleteLibrary(selection.value.map((item) => item.id))
    ElMessage.success(t('cases.deleted'))
    await loadCases()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

async function updateResult(row: LibraryCase, value: string) {
  try {
    const labels: Record<string, string> = {
      not_run: '未执行',
      passed: '通过',
      failed: '失败',
      blocked: '阻塞'
    }
    await testcaseApi.updateLibrary(row.id, {
      tags: withTag(row.tags, RESULT_PREFIX, value),
      test_result: labels[value] || value,
      version: row.version || 1
    })
    row.tags = withTag(row.tags, RESULT_PREFIX, value)
    row.test_result = labels[value] || value
    ElMessage.success(t('cases.resultUpdated'))
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

/* ===== 导出 / 导入 ===== */
const CSV_HEADERS = [
  '用例ID',
  '用例标题',
  '主功能',
  '子功能',
  '优先级',
  '前置条件',
  '测试步骤',
  '预期结果',
  '测试结果'
]

function exportCsv() {
  const rows = filtered.value
  if (rows.length === 0) {
    ElMessage.warning(t('cases.exportEmpty'))
    return
  }
  const data = rows.map((row) => [
    row.test_id,
    row.title,
    row.module,
    caseSubFunction(row),
    row.priority,
    toLines(row.preconditions).join(' | '),
    toLines(row.test_steps).join(' | '),
    row.expected_result || '',
    t(`cases.result.${caseResult(row)}`)
  ])
  downloadCsv(`testcases-${new Date().toISOString().slice(0, 10)}.csv`, [CSV_HEADERS, ...data])
  ElMessage.success(t('cases.exportDone', { count: rows.length }))
}

function downloadTemplate() {
  downloadCsv('testcases-template.csv', [
    CSV_HEADERS,
    ['', '登录-账号密码正确', '登录模块', '账号密码登录', 'P0', '已注册账号', '输入账号 | 输入密码 | 点击登录', '登录成功并跳转首页', '未执行']
  ])
}

function parseCsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index]
    if (quoted) {
      if (char === '"') {
        if (text[index + 1] === '"') {
          cell += '"'
          index += 1
        } else {
          quoted = false
        }
      } else {
        cell += char
      }
      continue
    }
    if (char === '"') {
      quoted = true
    } else if (char === ',') {
      row.push(cell)
      cell = ''
    } else if (char === '\n') {
      row.push(cell)
      rows.push(row)
      row = []
      cell = ''
    } else if (char !== '\r') {
      cell += char
    }
  }
  if (cell || row.length > 0) {
    row.push(cell)
    rows.push(row)
  }
  return rows.filter((line) => line.some((value) => value.trim() !== ''))
}

const importVisible = ref(false)
const importRows = ref<Array<Record<string, string>>>([])
const importFileName = ref('')
const importing = ref(false)
const importInput = ref<HTMLInputElement | null>(null)

const HEADER_MAP: Record<string, string> = {
  用例id: 'test_id',
  用例ID: 'test_id',
  用例标题: 'title',
  标题: 'title',
  主功能: 'module',
  模块: 'module',
  子功能: 'sub',
  优先级: 'priority',
  前置条件: 'pre',
  测试步骤: 'steps',
  预期结果: 'expected',
  测试结果: 'result'
}

function openImport() {
  importVisible.value = true
  importRows.value = []
  importFileName.value = ''
}

async function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  importFileName.value = file.name
  const text = await file.text()
  const table = parseCsv(text)
  if (table.length < 2) {
    ElMessage.warning(t('cases.importEmpty'))
    return
  }
  const headers = table[0].map((header) => HEADER_MAP[header.trim()] || header.trim())
  importRows.value = table.slice(1).map((line) => {
    const record: Record<string, string> = {}
    headers.forEach((header, index) => {
      record[header] = (line[index] ?? '').trim()
    })
    return record
  })
  ElMessage.success(t('cases.importParsed', { count: importRows.value.length }))
}

function normalizeResult(value: string): string {
  const raw = value.trim()
  const map: Record<string, string> = {
    未执行: 'not_run',
    通过: 'passed',
    失败: 'failed',
    阻塞: 'blocked'
  }
  if (map[raw]) return map[raw]
  const key = raw.toLowerCase()
  if ((RESULT_OPTIONS as readonly string[]).includes(key)) return key
  return 'not_run'
}

function toPayload(record: Record<string, string>) {
  const steps = (record.steps || '').split('|').map((item) => item.trim()).filter(Boolean)
  return {
    title: record.title || '',
    module: record.module || '未分类',
    priority: PRIORITY_OPTIONS.includes(record.priority) ? record.priority : 'P2',
    preconditions: (record.pre || '').split('|').map((item) => item.trim()).filter(Boolean).join('\n'),
    test_steps: steps.join('\n'),
    expected_result: record.expected || '',
    test_type: DEFAULT_TEST_TYPE,
    test_method: DEFAULT_TEST_METHOD,
    status: DEFAULT_STATUS,
    project_id: projectId.value || undefined,
    tags: withTag(
      withTag(null, SUB_PREFIX, record.sub || ''),
      RESULT_PREFIX,
      normalizeResult(record.result || '')
    )
  }
}

async function submitImport() {
  const validRows = importRows.value.filter((row) => (row.title || '').trim())
  if (validRows.length === 0) {
    ElMessage.warning(t('cases.importEmpty'))
    return
  }
  importing.value = true
  try {
    const result = await testcaseApi.batchCreateLibrary(validRows.map(toPayload))
    ElMessage.success(t('cases.importDone', { count: result.created_count ?? validRows.length }))
    importVisible.value = false
    await loadCases()
  } catch (error) {
    ElMessage.error(resolveError(error, t('cases.importFailed')))
  } finally {
    importing.value = false
  }
}

/* ===== AI 生成 ===== */
const aiVisible = ref(false)
const aiAnalyses = ref<AnalysisRecord[]>([])
const aiAnalysisId = ref('')
const aiGenerating = ref(false)
const aiGenerated = ref<Array<Record<string, unknown>>>([])
const aiError = ref('')

async function openAi() {
  aiVisible.value = true
  aiGenerated.value = []
  aiError.value = ''
  try {
    const response = await workflowApi.listAnalyses(50)
    aiAnalyses.value = response.data.items
    aiAnalysisId.value = aiAnalyses.value[0]?.analysis_id || ''
  } catch {
    aiAnalyses.value = []
  }
}

async function generateCases() {
  if (!aiAnalysisId.value) {
    ElMessage.warning(t('cases.aiNeedAnalysis'))
    return
  }
  aiGenerating.value = true
  aiError.value = ''
  aiGenerated.value = []
  try {
    const response = await workflowApi.generateTestcases(aiAnalysisId.value)
    aiGenerated.value = (response.data?.test_cases ?? []) as Array<Record<string, unknown>>
    ElMessage.success(t('cases.aiDone', { count: aiGenerated.value.length }))
    // 生成结果已由后端直接写入用例库，这里同步刷新列表
    await loadCases()
  } catch (error) {
    aiError.value = resolveError(error, t('common.error'))
  } finally {
    aiGenerating.value = false
  }
}

async function closeAiDialog() {
  aiVisible.value = false
  await loadCases()
}

onMounted(async () => {
  await loadProjects()
  await loadVersions()
  await loadCases()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.cases')" :description="t('cases.desc')">
      <template #actions>
        <el-button @click="openImport">
          <el-icon class="btn-icon"><Upload /></el-icon>{{ t('cases.import') }}
        </el-button>
        <el-button @click="exportCsv">
          <el-icon class="btn-icon"><Download /></el-icon>{{ t('cases.export') }}
        </el-button>
        <el-button @click="openAi">
          <el-icon class="btn-icon"><MagicStick /></el-icon>{{ t('cases.aiGenerate') }}
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon class="btn-icon"><Plus /></el-icon>{{ t('cases.create') }}
        </el-button>
      </template>
    </PageHeader>

    <AppCard flush>
      <div class="filters">
        <el-select v-model="projectId" class="filters__item" :placeholder="t('cases.project')" @change="onProjectChange">
          <el-option :label="t('cases.allProjects')" value="" />
          <el-option v-for="item in projects" :key="item.project_id" :label="item.name" :value="item.project_id" />
        </el-select>

        <el-select
          v-model="versionId"
          class="filters__item"
          :disabled="!projectId"
          :placeholder="t('cases.version')"
          clearable
          @change="loadCases"
        >
          <el-option v-for="item in versions" :key="item.version_id" :label="item.name" :value="item.version_id" />
        </el-select>

        <el-select v-model="onlyReview" class="filters__item filters__item--sm" :placeholder="t('cases.reviewFilter')">
          <el-option :label="t('cases.allCases')" :value="false" />
          <el-option :label="t('cases.onlyReview')" :value="true" />
        </el-select>

        <el-input
          v-model="keyword"
          class="filters__search"
          :placeholder="t('cases.searchPlaceholder')"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="filterMain" class="filters__item" :placeholder="t('cases.mainFunction')" clearable>
          <el-option v-for="item in mainOptions" :key="item" :label="item" :value="item" />
        </el-select>

        <el-select v-model="filterSub" class="filters__item" :placeholder="t('cases.subFunction')" clearable>
          <el-option v-for="item in subOptions" :key="item" :label="item" :value="item" />
        </el-select>

        <el-select v-model="filterPriority" class="filters__item filters__item--sm" :placeholder="t('cases.priority')" clearable>
          <el-option v-for="item in PRIORITY_OPTIONS" :key="item" :label="item" :value="item" />
        </el-select>

        <el-select v-model="filterResult" class="filters__item" :placeholder="t('cases.testResult')" clearable>
          <el-option
            v-for="item in RESULT_OPTIONS"
            :key="item"
            :label="t(`cases.result.${item}`)"
            :value="item"
          />
        </el-select>

        <el-select v-model="filterAutomation" class="filters__item" :placeholder="t('automation.filter')" clearable>
          <el-option
            v-for="item in AUTOMATION_LEVELS"
            :key="item"
            :label="t(`automation.level.${item}`)"
            :value="item"
          />
          <el-option :label="t('automation.convertedOnly')" value="converted" />
        </el-select>

        <el-date-picker
          v-model="createdRange"
          class="filters__date"
          type="daterange"
          value-format="YYYY-MM-DD"
          :start-placeholder="t('common.startDate')"
          :end-placeholder="t('common.endDate')"
        />

        <el-button link type="primary" @click="resetFilters">{{ t('cases.reset') }}</el-button>
      </div>

      <div class="table-head">
        <span class="table-head__total">{{ t('cases.total', { total: filtered.length }) }}</span>
        <div class="table-head__right">
          <span v-if="selection.length" class="table-head__selected">
            {{ t('cases.selected', { count: selection.length }) }}
          </span>
          <el-button
            size="small"
            type="primary"
            plain
            :disabled="selection.length === 0"
            :loading="converting"
            @click="convertSelected()"
          >
            <el-icon class="btn-icon"><MagicStick /></el-icon>{{ t('automation.convertSelected') }}
          </el-button>
          <el-button
            size="small"
            type="danger"
            plain
            :disabled="selection.length === 0"
            @click="removeSelected"
          >
            <el-icon class="btn-icon"><Delete /></el-icon>{{ t('cases.batchDelete') }}
          </el-button>
        </div>
      </div>

      <LoadingState v-if="loading" variant="skeleton" :rows="6" />

      <ErrorState v-else-if="loadError" :message="loadError" show-retry @retry="loadCases" />

      <EmptyState
        v-else-if="filtered.length === 0"
        :title="t('cases.empty')"
        :description="t('cases.emptyDesc')"
      >
        <el-button type="primary" @click="openCreate">{{ t('cases.create') }}</el-button>
      </EmptyState>

      <template v-else>
        <el-table
          class="case-table"
          :data="paged"
          row-key="id"
          border
          @selection-change="onSelectionChange"
        >
          <el-table-column type="selection" width="44" />
          <el-table-column :label="t('cases.colId')" width="118">
            <template #default="{ row }">{{ row.case_no || row.test_id }}</template>
          </el-table-column>
          <el-table-column prop="module" :label="t('cases.mainFunction')" width="120" show-overflow-tooltip>
            <template #default="{ row }">{{ row.module || '-' }}</template>
          </el-table-column>
          <el-table-column :label="t('cases.subFunction')" width="120" show-overflow-tooltip>
            <template #default="{ row }">{{ caseSubFunction(row) || '-' }}</template>
          </el-table-column>
          <el-table-column :label="t('automation.column')" width="112" align="center">
            <template #default="{ row }">
              <el-tooltip
                v-if="assessmentOf(row)"
                placement="top"
                :content="assessmentOf(row)!.reasons.map((item) => `${item.points > 0 ? '+' : ''}${item.points} ${item.text}`).join('；')"
              >
                <span class="auto-badge" :class="`is-${assessmentOf(row)!.level}`">
                  {{ assessmentOf(row)!.score }} · {{ t(`automation.level.${assessmentOf(row)!.level}`) }}
                </span>
              </el-tooltip>
              <span v-else class="auto-badge is-unknown">{{ automationLoading ? '…' : '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column :label="t('cases.priority')" width="86" align="center">
            <template #default="{ row }">
              <StatusTag :value="row.priority" kind="priority" />
            </template>
          </el-table-column>
          <el-table-column :label="t('cases.colTitle')" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <span>{{ row.title }}</span>
              <el-tooltip
                v-if="row.needs_update"
                :content="row.update_reason || t('cases.needsReviewHint')"
                placement="top"
              >
                <span class="review-flag">{{ t('cases.needsReview') }}</span>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column :label="t('cases.colPrecondition')" min-width="130" show-overflow-tooltip>
            <template #default="{ row }">{{ summary(row.preconditions) }}</template>
          </el-table-column>
          <el-table-column :label="t('cases.colSteps')" min-width="150" show-overflow-tooltip>
            <template #default="{ row }">{{ summary(row.test_steps, 60) }}</template>
          </el-table-column>
          <el-table-column :label="t('cases.colExpected')" min-width="140" show-overflow-tooltip>
            <template #default="{ row }">{{ row.expected_result || '-' }}</template>
          </el-table-column>
          <el-table-column :label="t('cases.testResult')" width="100" align="center">
            <template #default="{ row }">
              <el-dropdown trigger="click" @command="(command: string) => updateResult(row, command)">
                <span class="result-pill" :class="`is-${caseResult(row)}`">
                  {{ t(`cases.result.${caseResult(row)}`) }}
                </span>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item v-for="item in RESULT_OPTIONS" :key="item" :command="item">
                      {{ t(`cases.result.${item}`) }}
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </template>
          </el-table-column>
          <el-table-column :label="t('cases.colActions')" width="150">
            <template #default="{ row }">
              <el-button link type="primary" @click="openDetail(row)">{{ t('cases.view') }}</el-button>
              <el-button link type="primary" @click="openEdit(row)">{{ t('cases.edit') }}</el-button>
              <el-button link type="danger" @click="removeCase(row)">{{ t('cases.delete') }}</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="pager">
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="filtered.length"
            layout="prev, pager, next"
            background
          />
        </div>
      </template>
    </AppCard>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="t('cases.detail')" size="520px">
      <template v-if="detailCase">
        <div class="detail-head">
          <span class="detail-head__id">{{ detailCase.case_no || detailCase.test_id }}</span>
          <StatusTag :value="detailCase.priority" kind="priority" />
          <span class="result-pill" :class="`is-${caseResult(detailCase)}`">
            {{ t(`cases.result.${caseResult(detailCase)}`) }}
          </span>
        </div>
        <h3 class="detail-title">{{ detailCase.title }}</h3>

        <div class="detail-row">
          <span>{{ t('cases.mainFunction') }}</span>
          <span>{{ detailCase.module || '-' }}</span>
        </div>
        <div class="detail-row">
          <span>{{ t('cases.subFunction') }}</span>
          <span>{{ caseSubFunction(detailCase) || '-' }}</span>
        </div>
        <div class="detail-row">
          <span>{{ t('cases.formTestType') }}</span>
          <span>{{ detailCase.test_type || '-' }}</span>
        </div>
        <div class="detail-row">
          <span>{{ t('cases.version') }}</span>
          <span>v{{ detailCase.version }}</span>
        </div>
        <div class="detail-row">
          <span>{{ t('common.createdAt') }}</span>
          <span>{{ formatDateTime(detailCase.created_at) }}</span>
        </div>
        <div class="detail-row">
          <span>{{ t('cases.updatedAt') }}</span>
          <span>{{ formatDateTime(detailCase.updated_at) }}</span>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('cases.colPrecondition') }}</p>
          <ul v-if="toLines(detailCase.preconditions).length" class="detail-list">
            <li v-for="(line, index) in toLines(detailCase.preconditions)" :key="index">{{ line }}</li>
          </ul>
          <p v-else class="detail-empty">-</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('cases.colSteps') }}</p>
          <ol v-if="toLines(detailCase.test_steps).length" class="detail-list detail-list--ordered">
            <li v-for="(line, index) in toLines(detailCase.test_steps)" :key="index">{{ line }}</li>
          </ol>
          <p v-else class="detail-empty">-</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('cases.colExpected') }}</p>
          <p class="detail-text">{{ detailCase.expected_result || '-' }}</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('automation.fitness') }}</p>
          <template v-if="assessmentOf(detailCase)">
            <div class="auto-score">
              <span class="auto-score__value">{{ assessmentOf(detailCase)!.score }}</span>
              <span class="auto-badge" :class="`is-${assessmentOf(detailCase)!.level}`">
                {{ t(`automation.level.${assessmentOf(detailCase)!.level}`) }}
              </span>
            </div>
            <div class="auto-dims">
              <span>{{ t('automation.dim.stability') }} {{ assessmentOf(detailCase)!.dimensions.stability }}/35</span>
              <span>{{ t('automation.dim.repeatability') }} {{ assessmentOf(detailCase)!.dimensions.repeatability }}/30</span>
              <span>{{ t('automation.dim.frequency') }} {{ assessmentOf(detailCase)!.dimensions.frequency }}/20</span>
              <span>{{ t('automation.dim.assertability') }} {{ assessmentOf(detailCase)!.dimensions.assertability }}/15</span>
            </div>
            <ul class="auto-reasons">
              <li
                v-for="reason in assessmentOf(detailCase)!.reasons"
                :key="reason.code"
                :class="`is-${reason.type}`"
              >
                <span class="auto-reasons__points">{{ reason.points > 0 ? `+${reason.points}` : reason.points }}</span>
                <span>{{ reason.text }}</span>
              </li>
            </ul>
            <p v-if="assessmentOf(detailCase)!.blockers.length" class="auto-blocker">
              {{ assessmentOf(detailCase)!.blockers[0].text }}
            </p>
            <p v-if="assessmentOf(detailCase)!.converted" class="auto-converted">
              {{ t('automation.alreadyConverted', { id: assessmentOf(detailCase)!.converted!.auto_id }) }}
            </p>
            <el-button
              v-else
              type="primary"
              plain
              size="small"
              :loading="converting"
              @click="convertSelected([detailCase.test_id])"
            >
              {{ t('automation.convertOne') }}
            </el-button>
          </template>
          <p v-else class="detail-empty">{{ automationLoading ? t('common.loading') : t('automation.noAssessment') }}</p>
        </div>

        <div class="detail-block">
          <p class="detail-block__label">{{ t('cases.history') }}</p>
          <LoadingState v-if="historyLoading" variant="skeleton" :rows="2" />
          <p v-else-if="historyItems.length === 0" class="detail-empty">{{ t('cases.historyEmpty') }}</p>
          <ul v-else class="history-list">
            <li v-for="(item, index) in historyItems" :key="index" class="history-row">
              <span class="history-row__action">{{ item.action }}</span>
              <span class="history-row__time">
                {{ item.changed_at ? formatDateTime(item.changed_at) : '-' }}
              </span>
            </li>
          </ul>
        </div>

        <div class="detail-actions">
          <el-button @click="openEdit(detailCase)">{{ t('cases.edit') }}</el-button>
          <el-button type="danger" plain @click="removeCase(detailCase)">{{ t('cases.delete') }}</el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 新增 / 编辑 -->
    <el-dialog
      v-model="formVisible"
      :title="editingId ? t('cases.formTitleEdit') : t('cases.formTitleCreate')"
      width="600px"
      align-center
    >
      <el-form label-position="top">
        <el-form-item :label="t('cases.formTitle')" required>
          <el-input v-model="form.title" maxlength="200" show-word-limit />
        </el-form-item>
        <div class="form-grid">
          <el-form-item :label="t('cases.mainFunction')">
            <el-input v-model="form.module" maxlength="100" />
          </el-form-item>
          <el-form-item :label="t('cases.formSubFunction')">
            <el-input v-model="form.subFunction" maxlength="100" />
          </el-form-item>
          <el-form-item :label="t('cases.priority')">
            <el-select v-model="form.priority">
              <el-option v-for="item in PRIORITY_OPTIONS" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
          <el-form-item :label="t('cases.testResult')">
            <el-select v-model="form.result">
              <el-option
                v-for="item in RESULT_OPTIONS"
                :key="item"
                :label="t(`cases.result.${item}`)"
                :value="item"
              />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item :label="t('cases.formPrecondition')">
          <el-input v-model="form.preconditions" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item :label="t('cases.formSteps')">
          <el-input v-model="form.steps" type="textarea" :rows="4" />
        </el-form-item>
        <el-form-item :label="t('cases.formExpected')">
          <el-input v-model="form.expected" type="textarea" :rows="2" />
        </el-form-item>
        <p class="form-hint">{{ t('cases.fieldHint') }}</p>
      </el-form>

      <template #footer>
        <el-button :disabled="formSaving" @click="formVisible = false">{{ t('cases.cancel') }}</el-button>
        <el-button type="primary" :loading="formSaving" @click="submitForm">{{ t('cases.save') }}</el-button>
      </template>
    </el-dialog>

    <!-- 导入 -->
    <el-dialog v-model="importVisible" :title="t('cases.importTitle')" width="560px" align-center>
      <p class="dialog-hint">{{ t('cases.importHint') }}</p>
      <div class="import-actions">
        <el-button size="small" @click="downloadTemplate">{{ t('cases.importTemplate') }}</el-button>
        <el-button size="small" @click="importInput?.click()">{{ t('cases.importFile') }}</el-button>
        <span v-if="importFileName" class="import-file">{{ importFileName }}</span>
      </div>
      <input ref="importInput" type="file" accept=".csv" class="hidden-input" @change="onImportFile" />
      <p v-if="importRows.length" class="import-count">
        {{ t('cases.importParsed', { count: importRows.length }) }}
      </p>

      <template #footer>
        <el-button :disabled="importing" @click="importVisible = false">{{ t('cases.cancel') }}</el-button>
        <el-button
          type="primary"
          :loading="importing"
          :disabled="importRows.length === 0"
          @click="submitImport"
        >
          {{ importing ? t('cases.importing') : t('cases.importStart') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- AI 生成 -->
    <el-dialog v-model="aiVisible" :title="t('cases.aiTitle')" width="720px" align-center>
      <p class="dialog-hint">{{ t('cases.aiHint') }}</p>

      <p v-if="aiAnalyses.length === 0" class="dialog-warn">{{ t('cases.aiNoAnalysis') }}</p>

      <el-form v-else label-position="top">
        <el-form-item :label="t('cases.aiAnalysis')">
          <el-select v-model="aiAnalysisId" filterable class="full-width">
            <el-option
              v-for="item in aiAnalyses"
              :key="item.analysis_id"
              :label="item.source_name || item.analysis_id"
              :value="item.analysis_id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <BugCorrelationCard :analysis-id="aiAnalysisId" :project-id="projectId" />

      <p v-if="aiError" class="dialog-error">{{ aiError }}</p>

      <div v-if="aiGenerated.length" class="ai-result">
        <p class="ai-result__count">{{ t('cases.aiDone', { count: aiGenerated.length }) }}</p>
        <ul class="ai-result__list">
          <li v-for="(item, index) in aiGenerated.slice(0, 5)" :key="index">
            {{ item.case_no || index + 1 }} · {{ item.title || '-' }}
          </li>
        </ul>
      </div>

      <template #footer>
        <el-button :disabled="aiGenerating" @click="aiVisible = false">{{ t('cases.cancel') }}</el-button>
        <el-button
          v-if="aiGenerated.length === 0"
          type="primary"
          :loading="aiGenerating"
          :disabled="aiAnalyses.length === 0"
          @click="generateCases"
        >
          {{ aiGenerating ? t('cases.aiGenerating') : t('cases.aiStart') }}
        </el-button>
        <el-button v-else type="primary" @click="closeAiDialog">
          {{ t('cases.cancel') }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 14px 16px;
  border-bottom: 1px solid var(--rt-border-soft);
}

.filters__item {
  width: 150px;
}

.filters__item--sm {
  width: 110px;
}

.filters__search {
  width: 240px;
}

.filters__date {
  width: 240px;
}

.table-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
}

.table-head__total {
  font-size: 12.5px;
  color: var(--rt-text-3);
}

.table-head__right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.table-head__selected {
  font-size: 12px;
  color: var(--rt-primary);
}

.case-table {
  width: 100%;
}

.result-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: var(--rt-radius-pill);
  font-size: 11.5px;
  cursor: pointer;
  background: var(--rt-surface-muted);
  color: var(--rt-text-2);
  white-space: nowrap;
}

.result-pill.is-passed {
  background: var(--rt-success-soft);
  color: var(--rt-success);
}

.result-pill.is-failed {
  background: var(--rt-danger-soft);
  color: var(--rt-danger);
}

.result-pill.is-blocked {
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.result-pill.is-not_run {
  background: var(--rt-surface-muted);
  color: var(--rt-text-3);
}

.pager {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px;
}

/* 抽屉 */
.detail-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.detail-head__id {
  font-family: var(--rt-font-mono);
  font-size: 12px;
  color: var(--rt-text-3);
}

.detail-title {
  margin: 0 0 14px;
  font-size: 16px;
  font-weight: 600;
  color: var(--rt-text);
  line-height: 1.5;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 7px 0;
  border-bottom: 1px solid var(--rt-border-soft);
  font-size: 12.5px;
  color: var(--rt-text-2);
}

.detail-row span:last-child {
  color: var(--rt-text);
  text-align: right;
}

.detail-block {
  margin-top: 16px;
}

.detail-block__label {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--rt-text-3);
}

.detail-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--rt-text);
}

.detail-list--ordered {
  padding-left: 20px;
}

.detail-text {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-surface-muted);
  font-size: 13px;
  line-height: 1.7;
  color: var(--rt-text);
  white-space: pre-wrap;
}

.detail-empty {
  margin: 0;
  font-size: 12.5px;
  color: var(--rt-text-3);
}

.history-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.history-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 0;
  font-size: 12px;
  color: var(--rt-text-2);
  border-bottom: 1px dashed var(--rt-border-soft);
}

.history-row__time {
  color: var(--rt-text-3);
}

.detail-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 22px;
}

/* 弹窗 */
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.form-grid :deep(.el-select) {
  width: 100%;
}

.form-hint {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

.dialog-hint {
  margin: 0 0 12px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--rt-text-2);
}

.dialog-warn {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-warning-soft);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--rt-warning-text);
}

.dialog-error {
  margin: 10px 0 0;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-danger-soft);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--rt-danger);
  word-break: break-word;
}

.import-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.import-file {
  font-size: 12px;
  color: var(--rt-text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.import-count {
  margin: 12px 0 0;
  font-size: 12.5px;
  color: var(--rt-primary);
}

.hidden-input {
  display: none;
}

.ai-result {
  margin-top: 12px;
  padding: 12px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.ai-result__count {
  margin: 0 0 6px;
  font-size: 12.5px;
  color: var(--rt-text);
}

.ai-result__list {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.8;
  color: var(--rt-text-2);
}

.full-width {
  width: 100%;
}

@media (max-width: 1200px) {
  .filters__search,
  .filters__date {
    width: 200px;
  }
}

.review-flag {
  margin-left: 6px;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  border-radius: 999px;
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
  border: 1px solid var(--rt-warning-border);
  white-space: nowrap;
}

/* ===== 自动化适配度 ===== */
.auto-badge {
  display: inline-block;
  padding: 0 8px;
  font-size: 12px;
  line-height: 20px;
  border-radius: 999px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.auto-badge.is-high {
  background: var(--rt-success-soft);
  color: var(--rt-success);
  border-color: var(--rt-success-border);
}

.auto-badge.is-medium {
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
  border-color: var(--rt-warning-border);
}

.auto-badge.is-low {
  background: var(--rt-surface-muted);
  color: var(--rt-text-2);
  border-color: var(--rt-border);
}

.auto-badge.is-unsuitable {
  background: var(--rt-danger-soft);
  color: var(--rt-danger);
  border-color: var(--rt-danger-border);
}

.auto-badge.is-unknown {
  color: var(--rt-text-3);
  border-color: var(--rt-border);
}

.auto-score {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 8px;
}

.auto-score__value {
  font-size: 26px;
  font-weight: 600;
  color: var(--rt-text);
}

.auto-dims {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--rt-text-2);
}

.auto-reasons {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 4px;
}

.auto-reasons li {
  display: flex;
  gap: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-2);
}

.auto-reasons__points {
  flex: 0 0 34px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.auto-reasons li.is-plus .auto-reasons__points {
  color: var(--rt-success);
}

.auto-reasons li.is-minus .auto-reasons__points {
  color: var(--rt-danger);
}

.auto-blocker {
  margin: 10px 0 0;
  font-size: 12px;
  color: var(--rt-danger);
}

.auto-converted {
  margin: 10px 0 0;
  font-size: 12px;
  color: var(--rt-text-2);
}
</style>
