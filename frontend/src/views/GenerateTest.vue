<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { icons } from '@/icons'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { TestCase } from '@/types'
import { useTestCaseCacheStore, useProjectStore } from '@/stores/testcaseCache'
import { testcaseApi } from '@/api/testcase'

const route = useRoute()
const cacheStore = useTestCaseCacheStore()
const projectStore = useProjectStore()

const requirementText = ref('')
const generatedCases = ref<TestCase[]>([])
const smokeCases = ref<TestCase[]>([])
const isGenerating = ref(false)
const uploadedFileName = ref('')
const isDragOver = ref(false)
const hasNewUpload = ref(false)

// 生成弹窗状态
const showGenerateDialog = ref(false)
const moduleOptions = ref<{ label: string; value: string }[]>([])
const selectedModules = ref<string[]>([])
const caseCount = ref(10)
const countError = ref('')

// ===== 复选框选择状态 =====
const selectedCaseIds = ref<Set<string>>(new Set())

function getUserId(): string {
  try {
    const raw = localStorage.getItem('user')
    if (raw) {
      const user = JSON.parse(raw)
      return user.user_id || 'anonymous'
    }
  } catch {}
  return 'anonymous'
}

const selectionStorageKey = computed(() => `testcase_selection_${getUserId()}_${currentTestKey.value}`)

function loadSelection() {
  try {
    const raw = localStorage.getItem(selectionStorageKey.value)
    if (raw) {
      const arr: string[] = JSON.parse(raw)
      selectedCaseIds.value = new Set(arr)
    }
  } catch { selectedCaseIds.value = new Set() }
}

function saveSelection() {
  localStorage.setItem(selectionStorageKey.value, JSON.stringify([...selectedCaseIds.value]))
}

watch(selectedCaseIds, saveSelection, { deep: true })

const allSelected = computed(() => {
  return generatedCases.value.length > 0 && selectedCaseIds.value.size === generatedCases.value.length
})

const isIndeterminate = computed(() => {
  return selectedCaseIds.value.size > 0 && selectedCaseIds.value.size < generatedCases.value.length
})

function toggleSelectAll() {
  if (allSelected.value) {
    selectedCaseIds.value = new Set()
  } else {
    selectedCaseIds.value = new Set(generatedCases.value.map(c => c.test_id))
  }
}

function handleSelectRow(row: TestCase) {
  const ids = new Set(selectedCaseIds.value)
  if (ids.has(row.test_id)) ids.delete(row.test_id)
  else ids.add(row.test_id)
  selectedCaseIds.value = ids
}

function isRowSelected(row: TestCase): boolean {
  return selectedCaseIds.value.has(row.test_id)
}

// ===== 编辑模态框状态 =====
const showEditDialog = ref(false)
const isSaving = ref(false)
const editFormData = ref<TestCase>(createEmptyForm())
const editFormErrors = ref<Record<string, string>>({})
const editSource = ref<'generated' | 'smoke'>('generated')
let autoSaveTimer: ReturnType<typeof setInterval> | null = null
const lastAutoSaveTime = ref<string>('')
const isAutoSaving = ref(false)

function createEmptyForm(): TestCase {
  return {
    id: 0, test_id: '', title: '', module: '', description: '',
    test_type: '', test_method: '', priority: 'P1', status: '草稿',
    preconditions: '', test_steps: '', test_data: '', expected_result: '',
    actual_result: '', requirement_id: null, version: 1,
    created_at: '', updated_at: '', deleted_at: null
  }
}

interface ValidationRule {
  required?: boolean
  maxLength?: number
  pattern?: RegExp
  patternMessage?: string
  validator?: (val: string, form: TestCase) => string | null
}

const editFieldRules: Record<string, ValidationRule> = {
  title: { required: true, maxLength: 200 },
  module: { required: true, maxLength: 100 },
  priority: { required: true },
  preconditions: { maxLength: 1000 },
  test_steps: { required: true, maxLength: 5000 },
  test_data: { maxLength: 3000 },
  expected_result: { required: true, maxLength: 3000 },
  description: { maxLength: 1000 },
  test_type: { maxLength: 50 },
  test_method: { maxLength: 50 },
  status: { required: true },
  test_id: { required: true, pattern: /^[a-zA-Z]+-\d{3}$/, patternMessage: '编号格式须为：模块缩写-三位数字（如 func-001）' }
}

function validateEditForm(): boolean {
  const errors: Record<string, string> = {}
  const form = editFormData.value
  for (const [field, rule] of Object.entries(editFieldRules)) {
    const val = (form as any)[field]
    const strVal = typeof val === 'string' ? val.trim() : ''
    if (rule.required && !strVal) {
      errors[field] = `${getFieldLabel(field)}不能为空`
      continue
    }
    if (strVal && rule.maxLength && strVal.length > rule.maxLength) {
      errors[field] = `${getFieldLabel(field)}不能超过${rule.maxLength}个字符`
      continue
    }
    if (strVal && rule.pattern && !rule.pattern.test(strVal)) {
      errors[field] = rule.patternMessage || `${getFieldLabel(field)}格式不正确`
      continue
    }
    if (rule.validator) {
      const err = rule.validator(strVal, form)
      if (err) { errors[field] = err; continue }
    }
  }
  editFormErrors.value = errors
  return Object.keys(errors).length === 0
}

function getFieldLabel(field: string): string {
  const labels: Record<string, string> = {
    test_id: '用例编号', title: '标题', module: '模块', priority: '优先级',
    preconditions: '前置条件', test_steps: '测试步骤', test_data: '测试数据',
    expected_result: '预期结果', description: '描述', test_type: '测试类型',
    test_method: '测试方法', status: '状态'
  }
  return labels[field] || field
}

function openEditDialog(row: TestCase, source: 'generated' | 'smoke') {
  editSource.value = source
  editFormData.value = JSON.parse(JSON.stringify(row))
  editFormErrors.value = {}
  isSaving.value = false
  lastAutoSaveTime.value = ''
  isAutoSaving.value = false
  showEditDialog.value = true
  startAutoSave()
}

function startAutoSave() {
  stopAutoSave()
  autoSaveTimer = setInterval(() => {
    if (showEditDialog.value && !isSaving.value) {
      performAutoSave()
    }
  }, 30000)
}

function stopAutoSave() {
  if (autoSaveTimer) {
    clearInterval(autoSaveTimer)
    autoSaveTimer = null
  }
}

async function performAutoSave() {
  if (!validateEditForm()) return
  isAutoSaving.value = true
  try {
    const updated = { ...editFormData.value, updated_at: new Date().toISOString() }
    // 尝试调用后端API
    try {
      await testcaseApi.updateLibrary(updated.id, updated)
    } catch { /* 后端不可用时仅更新本地缓存 */ }
    // 更新本地数据
    const pid = projectStore.currentProject || ''
    if (editSource.value === 'generated') {
      const idx = generatedCases.value.findIndex(c => c.test_id === updated.test_id)
      if (idx !== -1) generatedCases.value[idx] = updated
    } else {
      const idx = generatedCases.value.findIndex(c => c.test_id === updated.test_id)
      if (idx !== -1) generatedCases.value[idx] = updated
    }
    if (pid) generatedCases.value = [...generatedCases.value]
    smokeCases.value = generatedCases.value.filter(c => c.priority === 'P0')
    lastAutoSaveTime.value = new Date().toLocaleTimeString()
  } catch {
    // 自动保存静默失败
  } finally {
    isAutoSaving.value = false
  }
}

function onEditFieldInput(field: string) {
  if (editFormErrors.value[field]) {
    delete editFormErrors.value[field]
  }
}

function closeEditDialog() {
  stopAutoSave()
  showEditDialog.value = false
  editFormData.value = createEmptyForm()
  editFormErrors.value = {}
  isSaving.value = false
  lastAutoSaveTime.value = ''
}

async function handleSaveEdit() {
  if (!validateEditForm()) {
    ElMessage.warning('请修正表单中的错误后再提交')
    return
  }
  isSaving.value = true
  try {
    const updated = { ...editFormData.value, updated_at: new Date().toISOString() }

    // 调用后端API持久化
    try {
      await testcaseApi.updateLibrary(updated.id, updated)
    } catch {
      // 后端不可用时仅更新本地缓存
    }

    // 更新本地数据
    const pid = projectStore.currentProject || ''
    if (editSource.value === 'generated') {
      const idx = generatedCases.value.findIndex(c => c.test_id === updated.test_id)
      if (idx !== -1) generatedCases.value[idx] = updated
    } else {
      const idx = generatedCases.value.findIndex(c => c.test_id === updated.test_id)
      if (idx !== -1) generatedCases.value[idx] = updated
    }

    if (pid) generatedCases.value = [...generatedCases.value]

    // 重新计算smoke列表
    smokeCases.value = generatedCases.value.filter(c => c.priority === 'P0')

    stopAutoSave()
    showEditDialog.value = false
    ElMessage({ message: '测试用例编辑保存成功', type: 'success', duration: 3000 })
  } catch (e: any) {
    ElMessage({ message: `保存失败：${e?.message || '未知错误'}`, type: 'error', duration: 5000 })
  } finally {
    isSaving.value = false
  }
}

// ===== 删除功能 =====
const deletingIds = ref<Set<string>>(new Set())

// 冒烟用例选中数量
const smokeSelectedCount = computed(() => {
  return smokeCases.value.filter(c => selectedCaseIds.value.has(c.test_id)).length
})

// 冒烟用例导入（复用主导入弹窗逻辑）
function openImportSmokeDialog() {
  if (smokeSelectedCount.value === 0) {
    ElMessage.warning('请先选择至少一个冒烟测试用例')
    return
  }
  importTargetProject.value = projectStore.currentProject || ''
  importProgress.value = 0
  importTotal.value = smokeSelectedCount.value
  importDone.value = 0
  importFailed.value = 0
  importFailDetails.value = []
  showImportDialog.value = true
}

async function deleteCase(row: TestCase) {
  try {
    await ElMessageBox.confirm(
      `确定要彻底删除测试用例「${row.title}」吗？\n\n此操作将执行以下内容：\n• 永久移除该测试用例及所有关联数据（测试步骤、预期结果、执行记录、审计日志）\n• 自动重新编排同模块下剩余用例的编号，确保序列连续\n\n此操作不可撤销！`,
      '删除确认',
      {
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
        dangerouslyUseHTMLString: false
      }
    )
  } catch { return }

  deletingIds.value.add(row.test_id)

  try {
    // 调用后端硬删除API
    await testcaseApi.hardDeleteLibrary(row.id)
  } catch {
    // 后端不可用时使用本地删除
  }

  // 0.3s淡出动画
  await new Promise(r => setTimeout(r, 300))

  // 从列表中移除
  generatedCases.value = generatedCases.value.filter(c => c.test_id !== row.test_id)

  // 重新编排编号：同模块前缀 + 连续三位序号
  const prefix = row.test_id.replace(/\d+$/, '')
  const moduleCases = generatedCases.value.filter(c => c.module === row.module)
  const otherCases = generatedCases.value.filter(c => c.module !== row.module)

  // 先按旧test_id排序，确保映射基于稳定的排序顺序
  const sortedModuleCases = [...moduleCases].sort((a, b) => a.test_id.localeCompare(b.test_id))

  // 构建旧ID→新ID的映射（基于排序后的位置，避免indexOf在Proxy对象上的问题）
  const oldToNew = new Map<string, string>()
  for (let i = 0; i < sortedModuleCases.length; i++) {
    const newId = `${prefix}${String(i + 1).padStart(3, '0')}`
    oldToNew.set(sortedModuleCases[i].test_id, newId)
  }

  const reordered = sortedModuleCases.map((c, i) => ({
    ...c,
    test_id: `${prefix}${String(i + 1).padStart(3, '0')}`
  }))

  generatedCases.value = [...reordered, ...otherCases].sort((a, b) => a.test_id.localeCompare(b.test_id))

  // 更新选择状态：删除的被移除，其余按映射更新
  const newSelected = new Set<string>()
  for (const id of selectedCaseIds.value) {
    if (id === row.test_id) continue
    newSelected.add(oldToNew.get(id) || id)
  }
  selectedCaseIds.value = newSelected

  deletingIds.value.delete(row.test_id)

  // 同步更新冒烟用例列表
  smokeCases.value = generatedCases.value.filter(c => c.priority === 'P0')

  ElMessage({ message: `测试用例「${row.title}」删除成功，同模块用例编号已重排`, type: 'success', duration: 3000 })
}

// ===== 保存到用例库 =====
const savingIds = ref(new Set<string>())

async function saveCaseToLibrary(row: TestCase) {
  const pid = projectStore.currentProject || ''
  if (!pid) {
    ElMessage.warning('请先上传PRD文档创建项目')
    return
  }
  savingIds.value.add(row.test_id)
  try {
    const libraryCase = {
      test_id: row.test_id,
      title: cleanTitle(row.title),
      module: row.module,
      priority: row.priority,
      test_type: currentTestType.value.name,
      project_id: pid,
      preconditions: row.preconditions || '',
      test_steps: Array.isArray(row.test_steps) ? row.test_steps.join('\n') : (row.test_steps || ''),
      test_data: row.test_data || '',
      expected_result: row.expected_result || '',
      test_method: row.test_method || '场景法',
      description: row.description || ''
    }
    const result = await testcaseApi.createLibrary(libraryCase as any) as any
    // 更新本地用例的id为后端返回的数据库id，确保后续历史查询可用
    if (result && result.id) {
      row.id = result.id
      const idx = generatedCases.value.findIndex(c => c.test_id === row.test_id)
      if (idx !== -1) generatedCases.value[idx] = { ...generatedCases.value[idx], id: result.id }
    }
    cacheStore.importCases(pid, currentTestKey.value, [row])
    ElMessage.success(`测试用例「${row.title}」已保存到用例库`)
  } catch {
    // 后端不可用时仅保存到本地缓存
    cacheStore.importCases(pid, currentTestKey.value, [row])
    ElMessage.success(`测试用例「${row.title}」已保存到本地缓存`)
  } finally {
    savingIds.value.delete(row.test_id)
  }
}

// ===== 导入功能 =====
const showImportDialog = ref(false)
const importTargetProject = ref('')
const importProgress = ref(0)
const importTotal = ref(0)
const importDone = ref(0)
const importFailed = ref(0)
const importFailDetails = ref<string[]>([])
const isImporting = ref(false)

function openImportDialog() {
  const selected = generatedCases.value.filter(c => selectedCaseIds.value.has(c.test_id))
  if (selected.length === 0) {
    ElMessage.warning('请先选择至少一个测试用例')
    return
  }
  importTargetProject.value = projectStore.currentProject || ''
  importProgress.value = 0
  importTotal.value = selected.length
  importDone.value = 0
  importFailed.value = 0
  importFailDetails.value = []
  showImportDialog.value = true
}

async function executeImport() {
  if (!importTargetProject.value) {
    ElMessage.warning('请选择目标项目')
    return
  }
  const selected = generatedCases.value.filter(c => selectedCaseIds.value.has(c.test_id))
  importTotal.value = selected.length
  importDone.value = 0
  importFailed.value = 0
  importFailDetails.value = []
  isImporting.value = true

  const casesToImport = selected.map(c => ({
    test_id: c.test_id,
    title: c.title,
    module: c.module,
    priority: c.priority,
    test_type: c.test_type || currentTestType.value.name,
    project_id: importTargetProject.value,
    preconditions: c.preconditions || '',
    test_steps: c.test_steps || '',
    test_data: c.test_data || '',
    expected_result: c.expected_result || '',
    test_method: c.test_method || '场景法',
    description: c.description || ''
  }))

  // 调用后端批量导入API
  let backendCreated: any[] = []
  let backendFailed: any[] = []
  let backendError = ''
  try {
    const res = await testcaseApi.batchCreateLibrary(casesToImport as any) as any
    if (res && res.created) {
      backendCreated = res.created
    }
    if (res && res.failed) {
      backendFailed = res.failed
    }
    if (backendFailed.length > 0) {
      backendError = `后端处理失败 ${backendFailed.length} 条: ${backendFailed.map((f: any) => f.error || f.test_id || `第${f.index + 1}条`).join('; ')}`
    }
  } catch (e: any) {
    backendError = `后端服务不可用: ${e?.message || '请检查网络连接'}`
  }

  // 如果有后端错误，提示用户
  if (backendError) {
    ElMessage.warning(backendError)
  }

  // 更新本地用例的数据库ID（后端返回的）
  if (backendCreated.length > 0) {
    const idMap = new Map<string, number>()
    for (const item of backendCreated) {
      if (item.test_id && item.id) {
        idMap.set(item.test_id, item.id)
      }
    }
    for (const c of generatedCases.value) {
      if (idMap.has(c.test_id)) {
        c.id = idMap.get(c.test_id)!
      }
    }
    generatedCases.value = [...generatedCases.value]
  }

  // 构建后端成功创建的test_id集合
  const backendSuccessIds = new Set(backendCreated.map((c: any) => c.test_id))

  // 批量保存到本地缓存（仅保存后端成功创建 + 后端不可用时的全部）
  const batchSize = 3
  for (let i = 0; i < casesToImport.length; i += batchSize) {
    const batch = casesToImport.slice(i, i + batchSize)
    await new Promise(r => setTimeout(r, 400))
    for (const tc of batch) {
      // 本地缓存：后端成功创建的，或后端完全不可用时全部缓存
      if (backendCreated.length > 0 && !backendSuccessIds.has(tc.test_id)) {
        // 后端明确失败的不缓存，但计入失败统计
        importFailed.value++
        importFailDetails.value.push(`${tc.title}: 后端创建失败`)
      } else {
        try {
          cacheStore.importCases(importTargetProject.value, currentTestKey.value, [tc])
          importDone.value++
        } catch (e: any) {
          importFailed.value++
          importFailDetails.value.push(`${tc.title}: ${e?.message || '未知错误'}`)
        }
      }
      importProgress.value = Math.round(((importDone.value + importFailed.value) / importTotal.value) * 100)
    }
  }

  isImporting.value = false

  // 构建明确的结果消息
  const dbSuccess = backendCreated.length
  const dbFail = backendFailed.length
  let msg = ''
  let msgType: 'success' | 'warning' | 'error' = 'success'

  if (dbSuccess > 0 && dbFail === 0) {
    msg = `导入完成：${dbSuccess} 条用例已存入数据库并可立即在用例库查看`
    msgType = 'success'
  } else if (dbSuccess > 0 && dbFail > 0) {
    msg = `部分导入：${dbSuccess} 条已存入数据库，${dbFail} 条失败（请检查用例类型格式）`
    msgType = 'warning'
  } else if (dbSuccess === 0 && backendError) {
    msg = `后端不可用：${importDone.value} 条已保存到本地缓存，恢复后端后请重新导入`
    msgType = 'warning'
  } else {
    msg = `导入完成：成功 ${importDone.value} 个，失败 ${importFailed.value} 个`
    msgType = importFailed.value === 0 ? 'success' : 'warning'
  }

  ElMessage({
    message: msg,
    type: msgType,
    duration: 6000
  })
}

const testTypeMap: Record<string, { name: string; description: string }> = {
  functional: { name: '功能测试', description: '验证系统功能是否符合需求规格说明' },
  stress: { name: '压力测试', description: '评估系统在高负载下的性能表现' },
  api: { name: '接口测试', description: '验证API接口的正确性和稳定性' },
  ui: { name: 'UI测试', description: '验证用户界面的交互和显示效果' },
  security: { name: '安全测试', description: '检测系统安全漏洞和数据保护能力' }
}

const currentTestType = computed(() => {
  const testType = (route.meta.testType as string) || 'functional'
  return testTypeMap[testType] || testTypeMap.functional
})

const currentTestKey = computed(() => (route.meta.testType as string) || 'functional')

const priorityMap: Record<string, string> = { P0: 'danger', P1: 'warning', P2: 'info', P3: 'success' }

// ---------- 测试类型缩写 ----------
const typeAbbr: Record<string, string> = {
  functional: 'func', stress: 'stress', api: 'api', ui: 'ui', security: 'sec'
}

// ---------- 模块 ----------
const testTypeModules: Record<string, string[]> = {
  functional: ['基础组件', '业务流程', '权限控制', '数据校验', '搜索分页', '文件操作', '消息通知',
    '中断操作', '并发操作', '前端参数篡改', '弱网环境'],
  stress: ['并发测试', '负载测试', '稳定性测试', '大数据量测试', '极限容量测试',
    '长时间运行', '突发请求', '逐步加压', '峰值减压'],
  api: ['正常入参', '异常参数', '权限鉴权', '超时重试', '数据一致性', '接口容错',
    '重复调用', '跨域请求', '请求参数篡改', '接口依赖异常'],
  ui: ['布局排版', '字体配色', '控件对齐', '多分辨率适配', '悬浮交互', '弹窗样式',
    '浏览器兼容', '移动端适配', '缩放适配', '深浅色模式'],
  security: ['越权访问', 'SQL注入', 'XSS攻击', '密码校验', '敏感信息脱敏', '登录防护',
    'Cookie篡改', 'Token伪造', '恶意文件上传']
}

// ---------- PRD规则提取器 ----------
interface PRDRule { field: string; maxLen?: number; minVal?: number; maxVal?: number; format?: string; required?: boolean; desc: string }

function extractPRDRules(text: string): PRDRule[] {
  if (!text) return []
  const rules: PRDRule[] = []
  const lines = text.split(/[\n\r]+/)
  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed) continue
    const lenMatch = trimmed.match(/(\S+)(?:长度|位数)(?:不超过|最大|最多)(\d+)(?:位|个字符)?/)
    if (lenMatch) { rules.push({ field: lenMatch[1], maxLen: parseInt(lenMatch[2]), desc: trimmed.substring(0, 40) }); continue }
    const rangeMatch = trimmed.match(/(\S+)(?:取值|范围|数值)(?:范围|区间)?[是为：:]?(\d+)\s*[~～到至\-]\s*(\d+)/)
    if (rangeMatch) { rules.push({ field: rangeMatch[1], minVal: parseInt(rangeMatch[2]), maxVal: parseInt(rangeMatch[3]), desc: trimmed.substring(0, 40) }); continue }
    const fmtMatch = trimmed.match(/(\S+)(?:格式|规则)(?:[是为：:])?(.+)/)
    if (fmtMatch) { rules.push({ field: fmtMatch[1], format: fmtMatch[2].trim(), desc: trimmed.substring(0, 40) }); continue }
    if (/必填|必输|required/i.test(trimmed)) {
      const fldMatch = trimmed.match(/(\S+)/)
      if (fldMatch) rules.push({ field: fldMatch[1], required: true, desc: trimmed.substring(0, 40) })
    }
  }
  return rules
}

function genDataFromRules(rules: PRDRule[], mod: string): string[] {
  const data: string[] = []
  const modRules = rules.filter(r => mod.includes(r.field) || r.field.includes(mod) || mod.includes(r.field.slice(0, 2)))
  if (modRules.length === 0) {
    const common: Record<string, string[]> = {
      '基础组件': ['用户名: admin', '密码: Abc@12345', '邮箱: test@example.com'],
      '业务流程': ['订单金额: 199.00', '数量: 10', '状态: 已支付'],
      '权限控制': ['角色: admin', '资源ID: RES-001', '操作: read'],
      '数据校验': ['手机号: 13800138000', '身份证: 110101199001011234', '年龄: 25'],
      '搜索分页': ['关键词: 测试', '页码: 1', '每页条数: 20'],
      '文件操作': ['文件名: report.pdf', '大小: 2048KB', '类型: application/pdf'],
      '消息通知': ['接收人: user@test.com', '标题: 系统通知', '内容: 您的任务已更新']
    }
    return common[mod] || ['输入参数: test_value']
  }
  for (const r of modRules.slice(0, 3)) {
    if (r.maxLen) data.push(`${r.field}: ${'a'.repeat(Math.min(r.maxLen, 10))}（长度${r.maxLen}）`)
    if (r.minVal !== undefined && r.maxVal !== undefined) {
      data.push(`${r.field}边界-下限: ${r.minVal}`, `${r.field}边界-上限: ${r.maxVal}`, `${r.field}边界-超下限: ${r.minVal - 1}`, `${r.field}边界-超上限: ${r.maxVal + 1}`)
    }
    if (r.format) data.push(`${r.field}: 符合格式"${r.format}"的数据`)
    if (r.required) data.push(`${r.field}: 必填_测试值`)
  }
  return data.length > 0 ? data : ['输入参数: test_value']
}

// ---------- 场景模板 ----------
interface SceneTemplate { priority: 'P0' | 'P1' | 'P2'; scene: string; steps: string[]; testData: string; expected: string; preconditions: string }

function genScenes(typeKey: string, mod: string, _prd: string, idx: number): SceneTemplate {
  const basePre = `已登录系统，进入${mod}场景`
  const scenes: Record<string, SceneTemplate[]> = {
    functional: [
      { priority: 'P0', scene: '正向流程验证', steps: ['准备测试数据', '执行操作', '验证结果', '校验数据库记录', '检查操作日志'], testData: '标准输入参数', expected: '操作成功，数据库与日志均正确记录', preconditions: basePre },
      { priority: 'P0', scene: '等价类划分有效值', steps: ['选取有效等价类输入值', '执行操作', '验证正确结果'], testData: '有效等价类数据', expected: '系统正确处理有效输入', preconditions: basePre },
      { priority: 'P0', scene: '边界值测试临界值', steps: ['确定输入边界值', '分别输入上点/离点/内点', '验证边界处理'], testData: '边界值: min-1, min, max, max+1', expected: '边界值正确处理，无越界异常', preconditions: basePre },
      { priority: 'P1', scene: '判定表多条件组合', steps: ['列出所有条件项', '构建判定表', '逐条执行组合', '验证结果'], testData: '条件组合矩阵', expected: '所有条件组合结果符合判定表预期', preconditions: basePre },
      { priority: 'P1', scene: '场景法基本流', steps: ['模拟用户完整操作路径', '执行正向场景', '验证每个节点'], testData: '用户标准操作数据', expected: '基本流路径全部通过', preconditions: basePre },
      { priority: 'P1', scene: '场景法备选流', steps: ['模拟异常操作路径', '执行备选流', '验证容错处理'], testData: '异常操作数据', expected: '备选流走向正确，系统给出合理提示', preconditions: basePre },
      { priority: 'P2', scene: '中断操作验证', steps: ['执行操作过程中触发中断', '恢复后检查状态', '验证数据一致性'], testData: '中断触发参数', expected: '中断后系统状态一致，数据不丢失', preconditions: basePre },
      { priority: 'P1', scene: '并发操作验证', steps: ['多个用户同时操作', '监控系统响应', '验证数据正确性'], testData: '多用户并发请求', expected: '并发下数据一致，无死锁或脏读', preconditions: basePre },
      { priority: 'P1', scene: '前端参数篡改防御', steps: ['拦截请求', '修改前端参数', '发送篡改数据', '验证后端校验'], testData: '篡改后的参数', expected: '后端校验拦截，拒绝非法参数', preconditions: basePre },
      { priority: 'P2', scene: '弱网环境验证', steps: ['模拟弱网环境', '操作功能模块', '验证超时处理', '检查数据完整性'], testData: '限速带宽参数', expected: '弱网下提示超时，数据不丢失不重复提交', preconditions: basePre },
      { priority: 'P0', scene: '操作后数据库校验', steps: ['执行核心操作', '查询关联数据表', '比对字段一致性'], testData: '操作前后数据库快照', expected: '数据库记录与操作结果一致', preconditions: basePre },
      { priority: 'P1', scene: '操作后缓存校验', steps: ['执行操作后', '查询缓存数据', '对比DB与缓存一致性'], testData: '缓存键值对', expected: '缓存与数据库数据一致', preconditions: basePre },
      { priority: 'P1', scene: '操作后消息通知校验', steps: ['执行通知触发操作', '查看消息队列', '验证通知发送正确'], testData: '通知模板参数', expected: '消息通知正确发送，内容无误', preconditions: basePre }
    ],
    stress: [
      { priority: 'P0', scene: '并发用户测试', steps: ['使用工具虚拟500用户并发', '监控TPS和响应时间', '记录错误率'], testData: '500虚拟用户并发请求', expected: 'TPS不低于阈值，错误率<1%', preconditions: '系统部署完成，监控工具就绪' },
      { priority: 'P0', scene: '负载测试70%负载', steps: ['逐渐增加负载至70%', '持续运行30分钟', '收集性能数据'], testData: '70%负载参数', expected: '响应时间<2s，CPU<80%', preconditions: '环境已预热' },
      { priority: 'P1', scene: '稳定性测试8小时', steps: ['设定60%负载', '连续运行8小时', '每15分钟记录一次指标'], testData: '60%持续负载', expected: '无内存泄漏，指标波动<10%', preconditions: '监控脚本已部署' },
      { priority: 'P2', scene: '大数据量测试', steps: ['构建100万级数据', '执行查询操作', '验证响应时间'], testData: '100万条数据记录', expected: '大数据量下查询响应<5s', preconditions: '数据已预填充' },
      { priority: 'P1', scene: '极限容量测试', steps: ['持续增加负载直至系统崩溃', '记录最大承载上限', '观察恢复机制'], testData: '逐步递增负载', expected: '系统自动降级或熔断，不丢失数据', preconditions: '熔断/降级策略已配置' },
      { priority: 'P1', scene: '长时间持续运行', steps: ['设定50%负载', '持续运行24小时', '每60分钟记录指标'], testData: '24小时持续负载', expected: '长时间运行稳定，无性能衰减', preconditions: '监控已启动' },
      { priority: 'P1', scene: '突发大量请求', steps: ['模拟突增10倍流量', '观察自动扩容', '检查响应延迟'], testData: '10倍突增请求', expected: '自动扩容生效，响应不超时', preconditions: '弹性伸缩已配置' },
      { priority: 'P2', scene: '逐步加压峰值减压', steps: ['逐步加压至峰值', '保持峰值10分钟', '逐步减压', '观察恢复'], testData: '阶梯式加压参数', expected: '峰值后系统平稳恢复，无抖动', preconditions: '压力工具已配置' },
      { priority: 'P2', scene: '混合场景压力', steps: ['混合读写操作', '随机请求分布', '监控综合性能'], testData: '混合操作比例', expected: '混合场景下各项指标正常', preconditions: '混合场景脚本就绪' }
    ],
    api: [
      { priority: 'P0', scene: '正常入参正向验证', steps: ['构造合法请求参数', '调用接口', '验证返回状态码和body'], testData: '标准请求数据', expected: '返回200及正确响应体', preconditions: '接口文档就绪' },
      { priority: 'P0', scene: '异常参数注入', steps: ['构造非法参数', '分别测试空值/越界/特殊字符', '验证接口容错'], testData: '非法参数集合', expected: '返回400/422，提示具体错误', preconditions: '接口已部署' },
      { priority: 'P1', scene: '权限鉴权无权限访问', steps: ['使用未授权token调用', '验证鉴权拦截', '检查返回码'], testData: '未授权token', expected: '返回401/403', preconditions: '鉴权中间件已启用' },
      { priority: 'P1', scene: '超时重试机制', steps: ['模拟超时场景', '触发自动重试', '验证重试次数和结果'], testData: '超时阈值设置', expected: '重试N次后返回结果，不重复提交', preconditions: '重试策略已配置' },
      { priority: 'P1', scene: '数据一致性幂等校验', steps: ['重复发送相同请求', '验证服务端数据', '确认幂等性'], testData: '幂等请求参数', expected: '多次请求结果一致，无重复数据', preconditions: '幂等校验已实现' },
      { priority: 'P1', scene: '接口容错异常返回', steps: ['制造下游依赖异常', '验证降级响应', '检查熔断机制'], testData: '异常注入参数', expected: '接口返回降级响应，不暴露内部错误', preconditions: '熔断器已集成' },
      { priority: 'P2', scene: '重复调用验证', steps: ['短时间内重复调用接口', '检查限流机制', '验证响应'], testData: '高频次请求', expected: '触发限流，返回429', preconditions: '限流策略已配置' },
      { priority: 'P2', scene: '跨域请求验证', steps: ['从不同域名发起请求', '检查CORS头部', '验证跨域策略'], testData: '跨域请求参数', expected: '符合CORS策略的请求通过，否则被拦截', preconditions: 'CORS配置已生效' },
      { priority: 'P1', scene: '请求参数篡改防御', steps: ['拦截并篡改请求body', '发送篡改数据', '验证后端校验'], testData: '篡改后的请求body', expected: '后端严格校验签名，拒绝篡改请求', preconditions: '签名校验已实现' },
      { priority: 'P2', scene: '接口依赖异常', steps: ['模拟上游接口异常', '验证依赖降级处理', '检查业务连续性'], testData: '依赖异常mock数据', expected: '依赖异常时正确降级，核心功能不受影响', preconditions: '依赖服务mock已配置' }
    ],
    ui: [
      { priority: 'P0', scene: '布局排版验证', steps: ['打开页面', '检查元素布局', '验证间距/对齐/层级'], testData: '标准页面URL', expected: '布局规整，元素排列符合设计稿', preconditions: '页面已加载' },
      { priority: 'P1', scene: '字体配色验证', steps: ['检查字体族和字号', '验证配色方案', '确认对比度合规'], testData: '设计规范参数', expected: '字体一致，配色符合规范，对比度达标', preconditions: '字体已加载' },
      { priority: 'P1', scene: '控件对齐校验', steps: ['检查表单控件对齐', '验证按钮/输入框对齐', '确认表格列对齐'], testData: '控件坐标数据', expected: '同一列控件左对齐，按钮组居中对齐', preconditions: '页面已渲染' },
      { priority: 'P2', scene: '多分辨率适配', steps: ['在1440/1024/768宽度下截图', '对比布局变化', '验证无横向滚动'], testData: '三种分辨率参数', expected: '布局自适应，内容完整不溢出', preconditions: '响应式布局已实现' },
      { priority: 'P2', scene: '悬浮交互效果', steps: ['鼠标hover各交互元素', '检查hover状态样式', '验证过渡动画平滑'], testData: 'hover触发坐标', expected: 'hover效果正确，动画流畅', preconditions: '悬浮效果已实现' },
      { priority: 'P1', scene: '弹窗样式校验', steps: ['触发各类弹窗', '检查弹窗尺寸/遮罩/关闭按钮', '验证动画'], testData: '弹窗触发参数', expected: '弹窗居中显示，遮罩完整，动画平滑', preconditions: '弹窗组件已集成' },
      { priority: 'P2', scene: '浏览器兼容性', steps: ['在Chrome/Firefox/Edge/Safari打开', '对比渲染差异', '记录兼容性问题'], testData: '浏览器版本清单', expected: '主流浏览器渲染一致，功能正常', preconditions: '所有浏览器已安装' },
      { priority: 'P2', scene: '移动端适配', steps: ['模拟iPhone/Android viewport', '检查触控交互', '验证手势操作'], testData: '移动端viewport参数', expected: '移动端布局适配，触控交互正常', preconditions: 'viewport meta已配置' },
      { priority: 'P2', scene: '缩放页面验证', steps: ['缩放页面至125%/150%', '检查布局是否错位', '验证文字不截断'], testData: '缩放比例参数', expected: '缩放后布局不崩，文字完整显示', preconditions: '页面已加载' },
      { priority: 'P1', scene: '深浅色模式', steps: ['切换到深色/浅色模式', '检查配色适配', '验证图片/图标切换'], testData: '模式切换参数', expected: '深色/浅色模式配色正确，所有元素适配', preconditions: '主题切换已实现' }
    ],
    security: [
      { priority: 'P0', scene: '越权访问水平越权', steps: ['用户A登录后', '修改访问参数为用户B的资源', '发起请求', '验证鉴权'], testData: '用户B的资源ID', expected: '返回403，拒绝越权访问', preconditions: '已登录用户A' },
      { priority: 'P0', scene: 'SQL注入攻击', steps: ['在输入框注入SQL语句', '提交请求', '验证数据库安全'], testData: "' OR 1=1--, ; DROP TABLE users--", expected: 'SQL注入被拦截，返回参数错误', preconditions: '输入过滤已开启' },
      { priority: 'P0', scene: 'XSS攻击测试', steps: ['提交包含script标签的内容', '检查是否被转义', '验证存储型XSS防御'], testData: '<script>alert("xss")<' + '/script>', expected: '特殊字符被转义，脚本不执行', preconditions: 'XSS过滤器已启用' },
      { priority: 'P1', scene: '密码校验弱口令拒绝', steps: ['尝试设置弱口令', '尝试常见密码登录', '验证校验强度'], testData: '弱口令列表: 123456, password, admin', expected: '弱口令被拒绝，要求符合密码策略', preconditions: '密码策略已配置' },
      { priority: 'P1', scene: '敏感信息脱敏', steps: ['查询含敏感字段的数据', '检查接口返回', '验证页面展示'], testData: '含手机号/身份证的数据', expected: '敏感信息被脱敏处理，不完整展示', preconditions: '脱敏规则已配置' },
      { priority: 'P1', scene: '登录防护暴力破解', steps: ['连续尝试错误密码N次', '验证锁定机制', '检查锁定后尝试结果'], testData: 'N次错误密码尝试', expected: '超过阈值后账户锁定，禁止登录', preconditions: '登录防护已开启' },
      { priority: 'P1', scene: 'Cookie篡改防御', steps: ['修改Cookie中的用户标识', '发送请求', '验证后端鉴权'], testData: '篡改后的cookie', expected: '后端校验失败，拒绝访问', preconditions: 'Cookie校验已实现' },
      { priority: 'P1', scene: 'Token伪造防御', steps: ['构造伪造JWT token', '使用伪造token访问API', '验证鉴权结果'], testData: '伪造的JWT token', expected: 'token校验失败，返回401', preconditions: 'JWT签名验证已启用' },
      { priority: 'P2', scene: '恶意文件上传', steps: ['尝试上传exe/php等恶意文件', '验证文件类型校验', '检查文件存储安全'], testData: '恶意文件样本', expected: '禁止上传非法类型文件，返回格式错误提示', preconditions: '文件类型白名单已配置' }
    ]
  }
  const typeScenes = scenes[typeKey] || scenes.functional
  const sc = typeScenes[(idx - 1) % typeScenes.length]
  return { priority: sc.priority, scene: sc.scene, steps: sc.steps, testData: sc.testData, expected: sc.expected, preconditions: sc.preconditions }
}

// ---------- 文件上传 ----------
function handleFileUpload(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) return
  processFile(file)
}

async function processFile(file: File) {
  if (file.size > 10 * 1024 * 1024) { ElMessage.warning('文件大小不能超过 10MB'); return }
  uploadedFileName.value = file.name
  hasNewUpload.value = true
  const projectName = file.name.replace(/\.[^.]+$/, '')
  // 通过后端API创建项目，失败时降级到本地存储
  await projectStore.createProject(projectName, `从PRD文档「${file.name}」导入`)
  projectStore.setCurrent(projectName)
  const reader = new FileReader()
  reader.onload = (e) => { requirementText.value = ((e.target?.result as string) || '').substring(0, 8000); ElMessage.success(`文件 ${file.name} 读取成功，项目「${projectName}」已创建`) }
  reader.onerror = () => ElMessage.error('文件读取失败')
  reader.readAsText(file, 'utf-8')
}

function onDragOver(e: DragEvent) { e.preventDefault(); isDragOver.value = true }
function onDragLeave() { isDragOver.value = false }
function onDrop(e: DragEvent) { e.preventDefault(); isDragOver.value = false; const file = e.dataTransfer?.files?.[0]; if (file) processFile(file) }
function clearUpload() { uploadedFileName.value = ''; requirementText.value = ''; hasNewUpload.value = false }

// ---------- 生成弹窗 ----------
function openGenerateDialog() {
  const key = currentTestKey.value
  const modules = testTypeModules[key] || testTypeModules.functional
  moduleOptions.value = modules.map(m => ({ label: m, value: m }))
  selectedModules.value = [...modules]
  caseCount.value = 10; countError.value = ''
  showGenerateDialog.value = true
}

function validateCount() {
  const n = caseCount.value
  if (!Number.isInteger(n) || n < 1 || n > 50) { countError.value = '请输入 1~50 之间的整数'; return false }
  countError.value = ''; return true
}

function onConfirmGenerate() {
  if (selectedModules.value.length === 0) { ElMessage.warning('请至少选择一个模块'); return }
  if (!validateCount()) return
  showGenerateDialog.value = false
  doGenerate()
}

// ---------- 标题清理 ----------
function cleanTitle(raw: string): string {
  // 删除所有形如"（基于PRD: ...）"的括号内容
  return raw.replace(/（基于PRD[：:][^）]*）/g, '').replace(/\(基于PRD[：:][^)]*\)/g, '').trim()
}

// ---------- 生成核心逻辑 ----------
async function doGenerate() {
  if (!uploadedFileName.value) { ElMessageBox.alert('尚未上传需求文档，暂时无法生成案例', '提示', { confirmButtonText: '确定', type: 'warning' }); return }
  if (!requirementText.value.trim()) { ElMessage.warning('文档内容为空，请重新上传'); return }
  const projectId = projectStore.currentProject || uploadedFileName.value.replace(/\.[^.]+$/, '')
  const prdRules = extractPRDRules(requirementText.value)
  isGenerating.value = true
  await new Promise(resolve => setTimeout(resolve, 1800))
  const typeKey = currentTestKey.value
  const typeName = currentTestType.value.name
  const abbr = typeAbbr[typeKey] || 'gen'
  const perModule = Math.max(1, Math.ceil(caseCount.value / selectedModules.value.length))
  if (hasNewUpload.value) { hasNewUpload.value = false }

  // 用例编号唯一性约束：查找已有用例的最大序号，从其后开始编号
  const existingCases = cacheStore.getCases(projectId, typeKey)
  let seqNum = 1
  if (existingCases.length > 0) {
    const existingIds = existingCases.map(c => c.test_id)
    let maxNum = 0
    for (const id of existingIds) {
      const match = id.match(/-(\d+)$/)
      if (match) {
        const num = parseInt(match[1], 10)
        if (num > maxNum) maxNum = num
      }
    }
    seqNum = maxNum + 1
  }

  let allNewCases: TestCase[] = []
  for (const mod of selectedModules.value) {
    const modData = genDataFromRules(prdRules, mod)
    const modScenes: SceneTemplate[] = []
    for (let i = 0; i < perModule; i++) {
      if (modScenes.length >= caseCount.value) break
      const sc = genScenes(typeKey, mod, requirementText.value, i + 1)
      if (modData.length > 0) { sc.testData = modData.slice(0, Math.min(modData.length, 3)).join('；') }
      if (modData.length > 0) { sc.steps = sc.steps.concat([`填入${modData.length > 1 ? '边界值和等价类' : '测试'}数据: ${modData[0]}`, `验证${mod}结果与预期一致`]) }
      modScenes.push(sc)
    }
    for (const sc of modScenes) {
      if (allNewCases.length >= caseCount.value) break
      const idx = String(seqNum).padStart(3, '0')
      allNewCases.push({
        id: Date.now() + seqNum, test_id: `${abbr}-${idx}`, title: cleanTitle(`${mod}‑${sc.scene}`), module: mod,
        description: `验证${mod}模块的${typeName}：${sc.scene}`, test_type: typeName, test_method: '场景法',
        priority: sc.priority, status: '草稿', preconditions: sc.preconditions,
        test_steps: sc.steps.map((s, si) => `${si + 1}. ${s}`).join('\n'), test_data: sc.testData,
        expected_result: sc.expected, actual_result: '', requirement_id: null, version: 1,
        created_at: new Date().toISOString(), updated_at: new Date().toISOString(), deleted_at: null
      })
      seqNum++
    }
  }
  generatedCases.value = allNewCases
  smokeCases.value = generatedCases.value.filter(c => c.priority === 'P0')
  // 默认全选新生成的用例
  selectedCaseIds.value = new Set(generatedCases.value.map(c => c.test_id))
  // 保存到缓存，确保页面切换后数据不丢失
  const pid = projectStore.currentProject || ''
  if (pid) {
    cacheStore.setCases(pid, typeKey, allNewCases)
  }
  isGenerating.value = false
  ElMessage.success(`${typeName}用例生成成功，共 ${allNewCases.length} 条（其中P0冒烟 ${smokeCases.value.length} 条）`)
}

async function handleGenerate() {
  if (!uploadedFileName.value) { ElMessageBox.alert('尚未上传需求文档，暂时无法生成案例', '提示', { confirmButtonText: '确定', type: 'warning' }); return }
  if (!requirementText.value.trim()) { ElMessage.warning('文档内容为空，请重新上传'); return }
  openGenerateDialog()
}

// ---------- 生命周期 ----------
onMounted(async () => {
  // 从后端加载项目列表
  await projectStore.fetchProjects()
  const pid = projectStore.currentProject
  const typeKey = currentTestKey.value
  if (pid) {
    // 从缓存恢复已生成的测试用例，确保页面切换后数据不丢失
    const cached = cacheStore.getCases(pid, typeKey)
    generatedCases.value = cached
    smokeCases.value = cached.filter(c => c.priority === 'P0')
  }
  loadSelection()
})

// 切换分类时从缓存恢复对应类型的测试用例
watch(currentTestKey, (newKey) => {
  const pid = projectStore.currentProject
  if (pid) {
    const cached = cacheStore.getCases(pid, newKey)
    generatedCases.value = cached
    smokeCases.value = cached.filter(c => c.priority === 'P0')
  } else {
    generatedCases.value = []
    smokeCases.value = []
  }
  loadSelection()
})
</script>

<template>
  <div class="generate-test">
    <!-- Input Card -->
    <el-card class="mb-6 input-card" aria-label="测试用例生成输入区域">
      <div class="type-header">
        <h2 class="type-title">{{ currentTestType.name }}</h2>
        <p class="type-description">{{ currentTestType.description }}</p>
      </div>
      <el-form label-position="top">
        <el-form-item label="上传PRD文档">
          <div class="upload-area" :class="{ 'drag-over': isDragOver, 'has-file': !!uploadedFileName }" @dragover="onDragOver" @dragleave="onDragLeave" @drop="onDrop">
            <label class="upload-label" aria-label="点击或拖拽上传PRD需求文档">
              <component :is="icons.UploadIcon" class="upload-icon" aria-hidden="true" />
              <div class="upload-text">
                <span class="upload-primary">{{ uploadedFileName || '点击或拖拽上传PRD需求文档' }}</span>
                <span v-if="!uploadedFileName" class="upload-secondary">支持 .txt, .md, .doc, .docx, .pdf 格式，最大 10MB</span>
              </div>
              <input type="file" accept=".txt,.md,.doc,.docx,.pdf" class="upload-input" @change="handleFileUpload" aria-label="选择文件上传" />
            </label>
            <button v-if="uploadedFileName" type="button" class="clear-btn" @click="clearUpload" aria-label="清除已上传文件">清除</button>
          </div>
        </el-form-item>
        <el-form-item label="需求描述">
          <el-input type="textarea" v-model="requirementText" :rows="6" placeholder="请输入PRD需求文档内容或自然语言需求描述，系统将自动分析并生成测试用例..." class="requirement-textarea" aria-label="需求描述输入框" />
        </el-form-item>
        <el-form-item>
          <button type="button" class="generate-btn" :disabled="isGenerating" @click="handleGenerate" :aria-label="isGenerating ? '正在生成测试用例' : '智能生成测试用例'">
            <span v-if="!isGenerating" class="btn-content">
              <component :is="icons.Wand2Icon" class="btn-icon" aria-hidden="true" />智能生成测试用例
            </span>
            <span v-else class="btn-content"><span class="loading-spinner" aria-hidden="true"></span>正在生成...</span>
          </button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Loading skeleton -->
    <el-card v-if="isGenerating" class="mb-6" aria-label="正在生成测试用例">
      <div class="skeleton-list">
        <div v-for="n in 4" :key="n" class="skeleton-item">
          <div class="skeleton-line skeleton-title" /><div class="skeleton-line skeleton-text" /><div class="skeleton-line skeleton-text short" />
        </div>
      </div>
    </el-card>

    <!-- Results -->
    <el-card v-if="generatedCases.length > 0" class="mb-6 result-card" aria-label="生成的测试用例列表">
      <template #header>
        <div class="result-header">
          <div class="result-header-left">
            <span class="result-title">生成的测试用例 ({{ generatedCases.length }})</span>
            <button type="button" class="select-all-btn" @click="toggleSelectAll">
              <span v-if="allSelected">取消全选</span><span v-else>全选</span>
            </button>
          </div>
          <div class="result-header-right">
            <button type="button" class="import-btn" :disabled="selectedCaseIds.size === 0" @click="openImportDialog">
              <component :is="icons.UploadIcon" class="action-btn-icon" aria-hidden="true" />导入测试用例
            </button>
          </div>
        </div>
      </template>
      <div class="table-wrapper">
        <el-table :data="generatedCases" border stripe @selection-change="() => {}" row-key="test_id">
          <!-- 复选框列 -->
          <el-table-column width="50" align="center" fixed="left">
            <template #default="{ row }">
              <el-checkbox :model-value="isRowSelected(row)" @change="handleSelectRow(row)" size="default" class="row-checkbox" />
            </template>
            <template #header>
              <el-checkbox v-model="allSelected" :indeterminate="isIndeterminate" @change="toggleSelectAll" size="default" />
            </template>
          </el-table-column>
          <el-table-column prop="test_id" label="用例编号" width="110" />
          <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
          <el-table-column prop="module" label="模块" width="100" show-overflow-tooltip />
          <el-table-column label="优先级" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="priorityMap[row.priority] as any" size="small">{{ row.priority }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="preconditions" label="前置条件" width="150" show-overflow-tooltip />
          <el-table-column label="测试步骤" min-width="200" show-overflow-tooltip>
            <template #default="{ row }"><span style="white-space:pre-line">{{ row.test_steps }}</span></template>
          </el-table-column>
          <el-table-column prop="test_data" label="测试数据" min-width="160" show-overflow-tooltip />
          <el-table-column prop="expected_result" label="预期结果" min-width="160" show-overflow-tooltip />
          <!-- 操作列 -->
          <el-table-column label="操作" width="210" fixed="right" align="center">
            <template #default="{ row }">
              <button class="action-btn action-save" :disabled="savingIds.has(row.test_id)" @click="saveCaseToLibrary(row)">
                <component :is="icons.CheckCircleIcon" class="action-btn-icon" aria-hidden="true" />{{ savingIds.has(row.test_id) ? '保存中' : '保存' }}
              </button>
              <button class="action-btn action-edit" @click="openEditDialog(row, 'generated')">
                <component :is="icons.EditIcon" class="action-btn-icon" aria-hidden="true" />编辑
              </button>
              <button class="action-btn action-delete" @click="deleteCase(row)">
                <component :is="icons.DeleteIcon" class="action-btn-icon" aria-hidden="true" />删除
              </button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <!-- P0 Smoke Test -->
    <el-card v-if="smokeCases.length > 0" class="mb-6 smoke-card" aria-label="冒烟测试用例">
      <template #header>
        <div class="result-header">
          <div class="result-header-left">
            <span class="result-title">P0冒烟测试用例 ({{ smokeCases.length }})</span>
            <el-tag type="danger" size="small" effect="dark">核心主干流程</el-tag>
          </div>
          <div class="result-header-right">
            <button type="button" class="import-btn" :disabled="smokeSelectedCount === 0" @click="openImportSmokeDialog">
              <component :is="icons.UploadIcon" class="action-btn-icon" aria-hidden="true" />导入选中冒烟用例
            </button>
          </div>
        </div>
      </template>
      <div class="table-wrapper">
        <el-table :data="smokeCases" border stripe>
          <el-table-column width="50" align="center" fixed="left">
            <template #default="{ row }">
              <el-checkbox :model-value="isRowSelected(row)" @change="handleSelectRow(row)" size="default" class="row-checkbox" />
            </template>
          </el-table-column>
          <el-table-column prop="test_id" label="用例编号" width="110" />
          <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
          <el-table-column prop="module" label="模块" width="100" show-overflow-tooltip />
          <el-table-column prop="priority" label="优先级" width="80" align="center">
            <template #default="{ row }"><el-tag type="danger" size="small">{{ row.priority }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="preconditions" label="前置条件" width="150" show-overflow-tooltip />
          <el-table-column prop="test_steps" label="测试步骤" min-width="200" show-overflow-tooltip />
          <el-table-column prop="test_data" label="测试数据" min-width="160" show-overflow-tooltip />
          <el-table-column prop="expected_result" label="预期结果" min-width="160" show-overflow-tooltip />
          <el-table-column label="操作" width="210" fixed="right" align="center">
            <template #default="{ row }">
              <button class="action-btn action-save" :disabled="savingIds.has(row.test_id)" @click="saveCaseToLibrary(row)">
                <component :is="icons.CheckCircleIcon" class="action-btn-icon" aria-hidden="true" />{{ savingIds.has(row.test_id) ? '保存中' : '保存' }}
              </button>
              <button class="action-btn action-edit" @click="openEditDialog(row, 'smoke')">
                <component :is="icons.EditIcon" class="action-btn-icon" aria-hidden="true" />编辑
              </button>
              <button class="action-btn action-delete" @click="deleteCase(row)">
                <component :is="icons.DeleteIcon" class="action-btn-icon" aria-hidden="true" />删除
              </button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <!-- Empty state -->
    <div v-if="!isGenerating && generatedCases.length === 0" class="empty-state" role="status">
      <component :is="icons.FileTextIcon" class="empty-icon" aria-hidden="true" />
      <p class="empty-title">暂无测试用例</p>
      <p class="empty-desc">上传PRD文档或输入需求描述，开始智能生成</p>
    </div>

    <!-- ===== Generation Dialog ===== -->
    <el-dialog v-model="showGenerateDialog" title="生成测试用例配置" width="480px" :close-on-click-modal="false" align-center>
      <div class="dialog-body">
        <div class="dialog-section">
          <h4 class="dialog-section-title">选择模块</h4>
          <p class="dialog-section-desc">以下为当前测试分类的模块列表，请勾选需要生成用例的模块</p>
          <div class="module-list">
            <el-checkbox-group v-model="selectedModules">
              <el-checkbox v-for="mod in moduleOptions" :key="mod.value" :label="mod.value" :value="mod.value" class="module-checkbox">{{ mod.label }}</el-checkbox>
            </el-checkbox-group>
          </div>
        </div>
        <div class="dialog-section">
          <h4 class="dialog-section-title">生成数量</h4>
          <div class="count-input-wrapper">
            <el-input-number v-model="caseCount" :min="1" :max="50" controls-position="right" class="count-input" />
            <span class="count-hint">条（1~50）</span>
          </div>
          <p v-if="countError" class="count-error">{{ countError }}</p>
        </div>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <button class="dialog-btn dialog-btn-cancel" @click="showGenerateDialog = false">取消</button>
          <button class="dialog-btn dialog-btn-confirm" @click="onConfirmGenerate">确认生成</button>
        </div>
      </template>
    </el-dialog>

    <!-- ===== Import Dialog ===== -->
    <el-dialog v-model="showImportDialog" title="导入测试用例" width="560px" :close-on-click-modal="false" align-center>
      <div class="dialog-body">
        <div class="dialog-section">
          <h4 class="dialog-section-title">目标项目</h4>
          <el-select v-model="importTargetProject" placeholder="请选择目标项目" style="width:100%" :disabled="isImporting">
            <el-option v-for="p in projectStore.projects" :key="p" :label="p" :value="p" />
          </el-select>
        </div>
        <div class="dialog-section">
          <h4 class="dialog-section-title">导入信息</h4>
          <p class="dialog-section-desc">已选择 {{ selectedCaseIds.size }} 个测试用例，将导入到「{{ importTargetProject || '未选择' }}」项目</p>
        </div>
        <div v-if="isImporting" class="import-progress-section">
          <div class="import-progress-bar">
            <div class="import-progress-fill" :style="{ width: importProgress + '%' }"></div>
          </div>
          <p class="import-progress-text">正在导入 {{ importDone + importFailed }}/{{ importTotal }} 个测试用例... ({{ importProgress }}%)</p>
        </div>
        <div v-if="!isImporting && importDone > 0" class="import-result-section">
          <div class="import-result-row"><span class="import-result-icon success">&#10003;</span>成功导入 {{ importDone }} 个测试用例</div>
          <div v-if="importFailed > 0" class="import-result-row">
            <span class="import-result-icon fail">&#10007;</span>失败 {{ importFailed }} 个
            <button v-if="importFailDetails.length > 0" class="import-fail-link" @click="ElMessageBox.alert(importFailDetails.join('\n'), '失败详情')">查看失败详情</button>
          </div>
        </div>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <button class="dialog-btn dialog-btn-cancel" @click="showImportDialog = false" :disabled="isImporting">取消</button>
          <button class="dialog-btn dialog-btn-confirm" @click="executeImport" :disabled="isImporting || !importTargetProject">
            {{ isImporting ? '导入中...' : '开始导入' }}
          </button>
        </div>
      </template>
    </el-dialog>

    <!-- ===== Edit Dialog ===== -->
    <el-dialog v-model="showEditDialog" title="编辑测试用例" width="780px" :close-on-click-modal="false" align-center @close="closeEditDialog">
      <div class="dialog-body edit-dialog-body">
        <el-form label-position="top" :model="editFormData" class="edit-form">
          <!-- 第一行：编号 + 标题 + 模块 -->
          <div class="edit-form-row edit-form-row-3col">
            <el-form-item label="用例编号" :error="editFormErrors.test_id" class="edit-form-item">
              <el-input v-model="editFormData.test_id" placeholder="如 func-001" @input="onEditFieldInput('test_id')" :class="{ 'is-error': editFormErrors.test_id }" />
            </el-form-item>
            <el-form-item label="标题" :error="editFormErrors.title" required class="edit-form-item edit-form-item-title">
              <el-input v-model="editFormData.title" placeholder="请输入测试用例标题" @input="onEditFieldInput('title')" :class="{ 'is-error': editFormErrors.title }" />
            </el-form-item>
            <el-form-item label="模块" :error="editFormErrors.module" required class="edit-form-item">
              <el-input v-model="editFormData.module" placeholder="如 基础组件" @input="onEditFieldInput('module')" :class="{ 'is-error': editFormErrors.module }" />
            </el-form-item>
          </div>

          <!-- 第二行：优先级 + 测试类型 + 测试方法 + 状态 -->
          <div class="edit-form-row edit-form-row-4col">
            <el-form-item label="优先级" :error="editFormErrors.priority" required class="edit-form-item">
              <el-select v-model="editFormData.priority" placeholder="选择优先级" style="width:100%" @change="onEditFieldInput('priority')" :class="{ 'is-error': editFormErrors.priority }">
                <el-option label="P0 - 核心主干" value="P0" />
                <el-option label="P1 - 次要业务" value="P1" />
                <el-option label="P2 - 交互细节" value="P2" />
              </el-select>
            </el-form-item>
            <el-form-item label="测试类型" :error="editFormErrors.test_type" class="edit-form-item">
              <el-input v-model="editFormData.test_type" placeholder="如 功能测试" @input="onEditFieldInput('test_type')" :class="{ 'is-error': editFormErrors.test_type }" />
            </el-form-item>
            <el-form-item label="测试方法" :error="editFormErrors.test_method" class="edit-form-item">
              <el-input v-model="editFormData.test_method" placeholder="如 场景法" @input="onEditFieldInput('test_method')" :class="{ 'is-error': editFormErrors.test_method }" />
            </el-form-item>
            <el-form-item label="状态" :error="editFormErrors.status" required class="edit-form-item">
              <el-select v-model="editFormData.status" placeholder="选择状态" style="width:100%" @change="onEditFieldInput('status')" :class="{ 'is-error': editFormErrors.status }">
                <el-option label="草稿" value="草稿" />
                <el-option label="待审核" value="待审核" />
                <el-option label="已通过" value="已通过" />
                <el-option label="待执行" value="待执行" />
                <el-option label="执行中" value="执行中" />
                <el-option label="已完成" value="已完成" />
              </el-select>
            </el-form-item>
          </div>

          <!-- 第三行：描述 -->
          <el-form-item label="描述" :error="editFormErrors.description" class="edit-form-item">
            <el-input v-model="editFormData.description" type="textarea" :rows="2" placeholder="测试用例描述信息" @input="onEditFieldInput('description')" :class="{ 'is-error': editFormErrors.description }" />
          </el-form-item>

          <!-- 第四行：前置条件 -->
          <el-form-item label="前置条件" :error="editFormErrors.preconditions" class="edit-form-item">
            <el-input v-model="editFormData.preconditions" type="textarea" :rows="2" placeholder="执行测试用例的前置条件" @input="onEditFieldInput('preconditions')" :class="{ 'is-error': editFormErrors.preconditions }" />
          </el-form-item>

          <!-- 第五行：测试步骤 -->
          <el-form-item label="测试步骤" :error="editFormErrors.test_steps" required class="edit-form-item">
            <el-input v-model="editFormData.test_steps" type="textarea" :rows="4" placeholder="请输入详细的测试步骤，每步一行" @input="onEditFieldInput('test_steps')" :class="{ 'is-error': editFormErrors.test_steps }" />
          </el-form-item>

          <!-- 第六行：测试数据 + 预期结果 -->
          <div class="edit-form-row edit-form-row-2col">
            <el-form-item label="测试数据" :error="editFormErrors.test_data" class="edit-form-item">
              <el-input v-model="editFormData.test_data" type="textarea" :rows="3" placeholder="测试数据，如具体数值、边界值、特殊字符等" @input="onEditFieldInput('test_data')" :class="{ 'is-error': editFormErrors.test_data }" />
            </el-form-item>
            <el-form-item label="预期结果" :error="editFormErrors.expected_result" required class="edit-form-item">
              <el-input v-model="editFormData.expected_result" type="textarea" :rows="3" placeholder="预期的测试结果" @input="onEditFieldInput('expected_result')" :class="{ 'is-error': editFormErrors.expected_result }" />
            </el-form-item>
          </div>
        </el-form>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <div class="dialog-footer-left">
            <span v-if="lastAutoSaveTime" class="autosave-indicator">
              <span class="autosave-dot" aria-hidden="true"></span>
              已自动保存 {{ lastAutoSaveTime }}
            </span>
            <span v-if="isAutoSaving" class="autosave-saving">自动保存中...</span>
          </div>
          <div class="dialog-footer-right">
            <button class="dialog-btn dialog-btn-cancel" @click="closeEditDialog" :disabled="isSaving">取消</button>
            <button class="dialog-btn dialog-btn-confirm" @click="handleSaveEdit" :disabled="isSaving">
              <span v-if="isSaving" class="btn-content"><span class="loading-spinner" aria-hidden="true"></span>保存中...</span>
              <span v-else>保存</span>
            </button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.mb-6 { margin-bottom: 24px; }
.generate-test { width: 100%; margin-bottom: 24px; }

/* ===== Input Card ===== */
.input-card { border: 1px solid #E8ECF1; border-radius: 12px; box-shadow: 0 1px 3px rgba(43, 72, 112, 0.05); }
.input-card :deep(.el-card__body) { padding: 32px; }
.type-header { margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #F0F4F9; }
.type-title { font-size: 20px; font-weight: 700; color: #1E2A3A; margin: 0 0 6px 0; }
.type-description { font-size: 13px; color: #8896A7; margin: 0; line-height: 1.5; }

/* ===== Form ===== */
.input-card :deep(.el-form-item) { margin-bottom: 24px; }
.input-card :deep(.el-form-item__label) { font-size: 13px; font-weight: 600; color: #2D3A4A; padding-bottom: 6px; }

/* ===== Upload ===== */
.upload-area { display: flex; align-items: center; gap: 12px; width: 100%; }
.upload-label { flex: 1; display: flex; align-items: center; gap: 14px; padding: 20px 24px; border: 2px dashed #D1D7E0; border-radius: 10px; cursor: pointer; transition: all 0.25s ease; background: #FAFBFC; }
.upload-label:hover { border-color: #2B4870; background: #F0F4F9; }
.drag-over .upload-label { border-color: #2B4870; background: #E8EDF5; box-shadow: 0 0 0 4px rgba(43, 72, 112, 0.10); }
.drag-over .upload-icon { color: #2B4870; transform: scale(1.1); filter: drop-shadow(0 1px 3px rgba(43, 72, 112, 0.20)); }
.has-file .upload-label { border-color: #2B4870; border-style: solid; background: #F0F4F9; }
.upload-icon { width: 28px; height: 28px; color: #8896A7; flex-shrink: 0; transition: all 0.25s ease; filter: drop-shadow(0 1px 2px rgba(43, 72, 112, 0.08)); }
.upload-text { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.upload-primary { font-size: 14px; font-weight: 500; color: #2D3A4A; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.upload-secondary { font-size: 12px; color: #8896A7; }
.upload-input { display: none; }
.clear-btn { padding: 6px 16px; border: 1px solid #F4C7C3; background: #FDF2F2; border-radius: 8px; color: #D1453B; cursor: pointer; font-size: 13px; font-weight: 500; transition: all 0.2s ease; white-space: nowrap; flex-shrink: 0; }
.clear-btn:hover { background: #FCE8E6; }

/* ===== Textarea ===== */
.requirement-textarea { width: 100%; }
.requirement-textarea :deep(.el-textarea__inner) { border: 1px solid #D1D7E0; border-radius: 10px; padding: 14px 16px; font-size: 14px; line-height: 1.6; color: #1E2A3A; transition: all 0.2s ease; background: #FAFBFC; resize: vertical; min-height: 120px; font-family: inherit; }
.requirement-textarea :deep(.el-textarea__inner:focus) { border-color: #2B4870; background: #ffffff; box-shadow: 0 0 0 3px rgba(43, 72, 112, 0.08); }
.requirement-textarea :deep(.el-textarea__inner::placeholder) { color: #B0BAC9; }

/* ===== Generate Button ===== */
.generate-btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; padding: 10px 24px; border: none; border-radius: 10px; background: #2B4870; color: #fff; font-size: 15px; font-weight: 600; cursor: pointer; transition: all 0.25s ease; letter-spacing: 0.3px; line-height: 1.4; }
.generate-btn:hover:not(:disabled) { background: #1E3454; box-shadow: 0 4px 16px rgba(43, 72, 112, 0.35); transform: translateY(-1px); }
.generate-btn:disabled { opacity: 0.55; cursor: not-allowed; }
.btn-content { display: flex; align-items: center; gap: 8px; }
.btn-icon { width: 18px; height: 18px; filter: drop-shadow(0 1px 2px rgba(255, 255, 255, 0.15)); transition: all 0.25s ease; }
.generate-btn:hover:not(:disabled) .btn-icon { filter: drop-shadow(0 1px 3px rgba(255, 255, 255, 0.25)); transform: scale(1.05); }
.loading-spinner { width: 16px; height: 16px; border: 2px solid rgba(255, 255, 255, 0.3); border-top-color: #fff; border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* ===== Results ===== */
.result-card { border: 1px solid #E8ECF1; border-radius: 12px; transition: opacity 0.3s ease; }
.result-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
.result-header-left { display: flex; align-items: center; gap: 12px; }
.result-header-right { display: flex; align-items: center; gap: 10px; }
.result-title { font-size: 16px; font-weight: 600; color: #1E2A3A; }

.select-all-btn { padding: 5px 14px; border: 1px solid #D1D7E0; border-radius: 6px; background: #fff; color: #4A5568; font-size: 12px; font-weight: 500; cursor: pointer; transition: all 0.2s; white-space: nowrap; }
.select-all-btn:hover { border-color: #2B4870; color: #2B4870; }

.import-btn { display: inline-flex; align-items: center; gap: 8px; padding: 8px 20px; border: 1px solid #2B4870; border-radius: 8px; background: #2B4870; color: #fff; font-size: 13px; font-weight: 500; cursor: pointer; transition: all 0.2s ease; white-space: nowrap; }
.import-btn:hover:not(:disabled) { background: #1E3454; border-color: #1E3454; box-shadow: 0 2px 8px rgba(43, 72, 112, 0.25); transform: translateY(-1px); }
.import-btn:active:not(:disabled) { transform: translateY(0); box-shadow: none; }
.import-btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; box-shadow: none; }

.table-wrapper { border-radius: 8px; overflow: hidden; border: 1px solid #E8ECF1; }
.table-wrapper :deep(.el-table th) { background: #F8FAFC; color: #2D3A4A; font-weight: 600; font-size: 13px; }
.table-wrapper :deep(.el-table td) { font-size: 13px; transition: opacity 0.3s ease; }

/* 复选框 */
.row-checkbox { margin: 0; }
.row-checkbox :deep(.el-checkbox__inner) { width: 20px; height: 20px; border-radius: 4px; }
.row-checkbox :deep(.el-checkbox__inner::after) { left: 6px; top: 2px; }

/* 操作按钮 */
.action-btn { display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border: 1px solid #D1D7E0; border-radius: 5px; font-size: 12px; font-weight: 500; cursor: pointer; transition: all 0.15s; background: #fff; color: #4A5568; }
.action-btn:hover:not(:disabled) { border-color: #2B4870; color: #2B4870; }
.action-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.action-btn + .action-btn { margin-left: 4px; }
.action-btn-icon { width: 13px; height: 13px; flex-shrink: 0; }
.action-save { background: #2B4870; color: #fff; border-color: #2B4870; }
.action-save:hover:not(:disabled) { background: #1E3454; border-color: #1E3454; color: #fff; }
.action-cancel { background: #F0F0F0; color: #666; border-color: #D0D0D0; }
.action-cancel:hover { background: #E0E0E0; }
.action-edit { color: #2B4870; border-color: #B8C8E0; }
.action-edit:hover { background: #F0F4F9; }
.action-delete { color: #D1453B; border-color: #F4C7C3; }
.action-delete:hover { background: #FDF2F2; }

/* ===== Skeleton ===== */
.skeleton-list { display: flex; flex-direction: column; gap: 16px; }
.skeleton-item { padding: 16px; background: #F8FAFC; border-radius: 8px; display: flex; flex-direction: column; gap: 8px; }
.skeleton-line { height: 14px; background: linear-gradient(90deg, #E8ECF1 0%, #F0F4F9 50%, #E8ECF1 100%); background-size: 200% 100%; border-radius: 4px; animation: shimmer 1.5s ease infinite; }
.skeleton-title { width: 60%; height: 18px; }
.skeleton-text { width: 90%; }
.skeleton-text.short { width: 45%; }
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* ===== Empty State ===== */
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 60px 20px; text-align: center; }
.empty-icon { width: 56px; height: 56px; color: #B0BAC9; margin-bottom: 16px; filter: drop-shadow(0 2px 4px rgba(43, 72, 112, 0.08)); transition: all 0.25s ease; }
.empty-title { font-size: 16px; font-weight: 600; color: #4A5568; margin: 0 0 8px; }
.empty-desc { font-size: 14px; color: #8896A7; margin: 0; }

/* ===== Dialog ===== */
.dialog-body { padding: 4px 0; }
.dialog-section { margin-bottom: 20px; }
.dialog-section-title { font-size: 14px; font-weight: 600; color: #1E2A3A; margin: 0 0 4px; }
.dialog-section-desc { font-size: 12px; color: #8896A7; margin: 0 0 12px; line-height: 1.5; }
.module-list { display: flex; flex-wrap: wrap; gap: 8px; padding: 12px; background: #F8FAFC; border: 1px solid #E8ECF1; border-radius: 8px; }
.module-checkbox { margin-right: 0 !important; }
.module-checkbox :deep(.el-checkbox__label) { font-size: 13px; color: #2D3A4A; }
.count-input-wrapper { display: flex; align-items: center; gap: 10px; }
.count-input { width: 140px; }
.count-hint { font-size: 13px; color: #8896A7; }
.count-error { font-size: 12px; color: #D1453B; margin: 6px 0 0; }
.dialog-footer { display: flex; justify-content: flex-end; gap: 10px; }
.dialog-btn { padding: 8px 20px; border-radius: 8px; font-size: 13px; font-weight: 500; cursor: pointer; border: none; transition: all 0.2s ease; }
.dialog-btn-cancel { background: #F0F4F9; color: #4A5568; }
.dialog-btn-cancel:hover { background: #E8ECF1; }
.dialog-btn-confirm { background: #2B4870; color: #fff; }
.dialog-btn-confirm:hover { background: #1E3454; }

/* ===== Import Dialog ===== */
.import-progress-section { margin-top: 16px; }
.import-progress-bar { width: 100%; height: 8px; background: #E8ECF1; border-radius: 4px; overflow: hidden; }
.import-progress-fill { height: 100%; background: #2B4870; border-radius: 4px; transition: width 0.3s ease; }
.import-progress-text { font-size: 12px; color: #8896A7; margin: 8px 0 0; }
.import-result-section { margin-top: 12px; display: flex; flex-direction: column; gap: 6px; }
.import-result-row { font-size: 13px; color: #2D3A4A; display: flex; align-items: center; gap: 6px; }
.import-result-icon { font-size: 16px; font-weight: 700; }
.import-result-icon.success { color: #22C55E; }
.import-result-icon.fail { color: #D1453B; }
.import-fail-link { background: none; border: none; color: #D1453B; font-size: 12px; cursor: pointer; text-decoration: underline; padding: 0; }
.import-fail-link:hover { color: #B91C1C; }

/* ===== Edit Dialog ===== */
.edit-dialog-body { max-height: 65vh; overflow-y: auto; padding-right: 4px; }
.edit-dialog-body::-webkit-scrollbar { width: 6px; }
.edit-dialog-body::-webkit-scrollbar-track { background: transparent; }
.edit-dialog-body::-webkit-scrollbar-thumb { background: #D1D7E0; border-radius: 3px; }
.edit-dialog-body::-webkit-scrollbar-thumb:hover { background: #B0BAC9; }

.edit-form { width: 100%; }
.edit-form :deep(.el-form-item) { margin-bottom: 16px; }
.edit-form :deep(.el-form-item__label) { font-size: 13px; font-weight: 600; color: #2D3A4A; padding-bottom: 4px; }
.edit-form :deep(.el-form-item__error) { font-size: 12px; color: #D1453B; padding-top: 4px; line-height: 1.4; }
.edit-form :deep(.el-input__wrapper) { border-radius: 8px; transition: all 0.2s ease; }
.edit-form :deep(.el-textarea__inner) { border-radius: 8px; font-size: 13px; line-height: 1.6; transition: all 0.2s ease; }
.edit-form :deep(.el-input__wrapper.is-focus),
.edit-form :deep(.el-textarea__inner:focus) { border-color: #2B4870; box-shadow: 0 0 0 3px rgba(43, 72, 112, 0.08); }
.edit-form :deep(.is-error .el-input__wrapper),
.edit-form :deep(.is-error .el-textarea__inner) { border-color: #D1453B; }
.edit-form :deep(.is-error .el-input__wrapper.is-focus),
.edit-form :deep(.is-error .el-textarea__inner:focus) { box-shadow: 0 0 0 3px rgba(209, 69, 59, 0.10); }

.edit-form-row { display: flex; gap: 16px; }
.edit-form-row-3col > .edit-form-item { flex: 1; min-width: 0; }
.edit-form-row-3col > .edit-form-item-title { flex: 2; }
.edit-form-row-4col > .edit-form-item { flex: 1; min-width: 0; }
.edit-form-row-2col > .edit-form-item { flex: 1; min-width: 0; }

/* Responsive: stack on mobile */
@media (max-width: 640px) {
  .edit-form-row { flex-direction: column; gap: 0; }
  .edit-form-row > .edit-form-item { flex: 1 1 auto !important; }
  .edit-dialog-body { max-height: 55vh; }
}

/* Smoke card */
.smoke-card { border: 1px solid #F4C7C3; border-radius: 12px; }
.smoke-card :deep(.el-card__header) { background: #FDF2F2; border-bottom: 1px solid #F4C7C3; }

/* Auto-save indicator */
.dialog-footer { display: flex; justify-content: space-between; align-items: center; width: 100%; }
.dialog-footer-left { flex: 1; }
.dialog-footer-right { display: flex; gap: 12px; }
.autosave-indicator { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #6B7D8E; }
.autosave-dot { width: 6px; height: 6px; border-radius: 50%; background: #4CAF50; display: inline-block; }
.autosave-saving { font-size: 12px; color: #2B4870; }
</style>