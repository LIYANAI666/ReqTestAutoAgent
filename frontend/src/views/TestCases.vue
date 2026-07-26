<script setup lang="ts">
import { ref, computed, onMounted, watch, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { icons } from '@/icons'
import { useProjectStore } from '@/stores/testcaseCache'
import { testcaseApi } from '@/api/testcase'
import type { TestCase } from '@/types'

const route = useRoute()
const projectStore = useProjectStore()

const testTypeKey = ref('functional')
const selectedRowKeys = ref<string[]>([])
const isLoading = ref(false)
const treeFilter = ref<{ type: string; module: string } | null>(null)
const keyword = ref('')
const debouncedKeyword = ref('')
let debounceTimer: ReturnType<typeof setTimeout> | null = null
const isSaving = ref(false)
const isDeleting = ref(false)
const tableRef = ref<any>(null)
const currentPage = ref(1)
const pageSize = ref(20)
const totalCount = ref(0)

// 用例库数据：仅从后端API加载，不使用共享缓存
const libraryCases = ref<TestCase[]>([])

// 编辑弹框
const editDialogVisible = ref(false)
const editForm = ref<TestCase>({} as TestCase)

// 保存弹框
const saveDialogVisible = ref(false)
const saveForm = ref({
  version: '',
  description: '',
  exportFormat: 'csv' as 'csv' | 'xlsx'
})

// 历史查看弹框
const historyDialogVisible = ref(false)
const historyLoading = ref(false)
const historyRecords = ref<any[]>([])

const hasFilterApplied = computed(() => treeFilter.value !== null || keyword.value.trim().length > 0)

const testTypeOptions = [
  { key: 'functional', label: '功能测试' },
  { key: 'ui', label: 'UI测试' },
  { key: 'api', label: '接口测试' },
  { key: 'unit', label: '单元测试' },
  { key: 'integration', label: '集成测试' },
  { key: 'system', label: '系统测试' },
  { key: 'e2e', label: '端到端测试' },
  { key: 'regression', label: '回归测试' },
  { key: 'performance', label: '性能测试' },
  { key: 'security', label: '安全测试' },
  { key: 'compatibility', label: '兼容性测试' },
  { key: 'smoke', label: '冒烟测试' },
  { key: 'usability', label: '可用性测试' },
  { key: 'boundary', label: '边界值测试' },
  { key: 'exception', label: '异常测试' }
]

const priorityMap: Record<string, string> = { P0: 'danger', P1: 'warning', P2: 'info' }

const currentProject = computed(() => {
  const qp = route.query.project as string
  return qp || projectStore.currentProject || ''
})

// 搜索防抖（300ms）
watch(keyword, (val) => {
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    debouncedKeyword.value = val
    currentPage.value = 1
  }, 300)
})

onUnmounted(() => {
  if (debounceTimer) clearTimeout(debounceTimer)
})

// 过滤后的测试用例（含关键词搜索 + 树形筛选）
const testCases = computed(() => {
  let all = libraryCases.value
  // 关键词搜索（使用防抖后的值）
  if (debouncedKeyword.value.trim()) {
    const kw = debouncedKeyword.value.toLowerCase()
    all = all.filter(c =>
      c.test_id?.toLowerCase().includes(kw) ||
      c.title?.toLowerCase().includes(kw) ||
      c.module?.toLowerCase().includes(kw) ||
      c.preconditions?.toLowerCase().includes(kw) ||
      c.test_steps?.toLowerCase().includes(kw) ||
      c.expected_result?.toLowerCase().includes(kw)
    )
  }
  // 树形筛选
  if (treeFilter.value) {
    all = all.filter(c => {
      const matchModule = treeFilter.value!.module ? c.module === treeFilter.value!.module : true
      const matchType = treeFilter.value!.type ? c.test_type === testTypeOptions.find(t => t.key === treeFilter.value!.type)?.label : true
      return matchModule && matchType
    })
  }
  return all
})

// 分页后的测试用例
const paginatedCases = computed(() => {
  totalCount.value = testCases.value.length
  const start = (currentPage.value - 1) * pageSize.value
  return testCases.value.slice(start, start + pageSize.value)
})

// 树形结构数据：与生成测试用例时的勾选选项保持一致
const treeData = computed(() => {
  const typeModules: Record<string, string[]> = {
    functional: ['基础组件', '业务流程', '数据管理', '系统配置', '集成对接'],
    stress: ['核心业务', '高并发查询', '数据写入', '批量处理', '长时任务'],
    api: ['数据接口', '业务接口', '第三方接口', '鉴权接口', '文件接口'],
    ui: ['首页/导航', '表单/列表', '弹窗/提示', '图表/看板', '移动端适配'],
    security: ['认证鉴权', '数据加密', '输入校验', '权限控制', '日志审计']
  }
  return testTypeOptions.map(t => ({
    id: t.key,
    label: t.label,
    children: (typeModules[t.key] || []).map(m => ({ id: `${t.key}-${m}`, label: m }))
  }))
})

function handleTreeNodeClick(data: any) {
  if (data.children) {
    if (treeFilter.value?.type === data.id && !treeFilter.value?.module) {
      treeFilter.value = null
    } else {
      treeFilter.value = { type: data.id, module: '' }
      testTypeKey.value = data.id
    }
  } else {
    const parentId = data.id.split('-')[0]
    if (treeFilter.value?.module === data.label && treeFilter.value?.type === parentId) {
      treeFilter.value = null
    } else {
      treeFilter.value = { type: parentId, module: data.label }
      testTypeKey.value = parentId
    }
  }
}

function clearTreeFilter() {
  treeFilter.value = null
}
function clearKeyword() {
  keyword.value = ''
}

function isTreeNodeActive(data: any): boolean {
  if (!treeFilter.value) return false
  if (data.children) {
    return treeFilter.value.type === data.id && !treeFilter.value.module
  }
  const parentId = data.id.split('-')[0]
  return treeFilter.value.module === data.label && treeFilter.value.type === parentId
}

// 当项目或测试类型变化时，从后端加载最新数据
async function loadFromBackendIfNeeded() {
  isLoading.value = true
  try {
    // 始终从后端获取最新数据，确保数据一致性
    // 有项目时按项目过滤，无项目时加载用户所有用例
    const params: Record<string, any> = { page_size: 100 }
    const project = currentProject.value
    if (project) {
      params.project_id = project
    }
    const res = await testcaseApi.getLibraryList(params)
    if (res && res.items && res.items.length > 0) {
      // 规范化：后端返回 steps（数组），前端统一使用 test_steps（字符串）
      libraryCases.value = res.items.map((item: any) => ({
        ...item,
        test_steps: item.test_steps
          || (Array.isArray(item.steps) ? item.steps.join('\n') : (item.steps || '')),
        preconditions: typeof item.preconditions === 'string'
          ? item.preconditions
          : (Array.isArray(item.preconditions) ? item.preconditions.join('\n') : (item.preconditions || '')),
        test_data: typeof item.test_data === 'string'
          ? item.test_data
          : (item.test_data ? JSON.stringify(item.test_data) : '')
      }))
    } else {
      libraryCases.value = []
    }
  } catch {
    libraryCases.value = []
  } finally {
    isLoading.value = false
  }
}

watch([currentProject, testTypeKey], () => {
  loadFromBackendIfNeeded()
}, { immediate: false })

onMounted(() => {
  const qp = route.query.project as string
  if (qp && projectStore.projects.includes(qp)) {
    projectStore.setCurrent(qp)
  }
  loadFromBackendIfNeeded()
})

// ===== 编辑弹框 =====
function openEditDialog(row: TestCase) {
  editForm.value = { ...row }
  editDialogVisible.value = true
}

function cancelEdit() {
  editDialogVisible.value = false
}

async function saveEdit() {
  const edited = editForm.value
  isSaving.value = true
  try {
    // 同步到后端：有id则更新，无id则创建
    let result: any
    if (edited.id) {
      result = await testcaseApi.updateLibrary(edited.id, { ...edited, version: edited.version })
    } else {
      result = await testcaseApi.createLibrary({
        ...edited,
        project_id: currentProject.value,
        test_type: edited.test_type || testTypeOptions.find(t => t.key === testTypeKey.value)?.label || '功能测试',
        status: '草稿'
      } as any)
    }
    // 更新本地列表
    const idx = libraryCases.value.findIndex(c => c.test_id === edited.test_id)
    if (idx !== -1) {
      libraryCases.value[idx] = { ...libraryCases.value[idx], ...edited }
    } else if (result) {
      libraryCases.value.push({ ...edited, id: result.id })
    }
    editDialogVisible.value = false
    ElMessage.success(`用例 ${edited.test_id} 已更新`)
  } catch {
    ElMessage.error('保存失败，请重试')
  } finally {
    isSaving.value = false
  }
}

// ===== 多选 =====
function handleSelectionChange(rows: TestCase[]) {
  selectedRowKeys.value = rows.map(r => r.test_id)
}

// ===== 保存选中测试用例（打开保存弹窗） =====
function handleSaveSelected() {
  if (!currentProject.value) {
    ElMessage.warning('请先选择项目')
    return
  }
  if (selectedRowKeys.value.length === 0) {
    ElMessage.warning('请先勾选需要保存的测试用例')
    return
  }
  saveForm.value = { version: '', description: '', exportFormat: 'csv' }
  saveDialogVisible.value = true
}

// ===== 执行保存到数据库 =====
async function executeSaveToDb() {
  isSaving.value = true
  try {
    const selected = testCases.value.filter(c => selectedRowKeys.value.includes(c.test_id))
    const casesToCreate = selected.map(c => ({
      test_id: c.test_id,
      title: c.title,
      module: c.module,
      priority: c.priority,
      test_type: c.test_type || testTypeOptions.find(t => t.key === testTypeKey.value)?.label || '功能测试',
      project_id: currentProject.value,
      preconditions: c.preconditions || '',
      test_steps: c.test_steps || '',
      test_data: c.test_data || '',
      expected_result: c.expected_result || '',
      test_method: c.test_method || '场景法',
      description: saveForm.value.description || c.description || '',
      status: '草稿'
    }))
    await testcaseApi.batchCreateLibrary(casesToCreate as any)
    ElMessage.success(`已保存 ${casesToCreate.length} 条用例到数据库`)
    selectedRowKeys.value = []
    tableRef.value?.clearSelection()
    await loadFromBackendIfNeeded()
  } catch {
    ElMessage.warning('保存到数据库失败，请重试')
  } finally {
    isSaving.value = false
  }
}

// ===== CSV字段转义 =====
function escapeCsvField(val: string): string {
  if (!val) return ''
  const str = String(val)
  // 如果字段包含逗号、双引号、换行符，需要用双引号包裹
  if (str.includes(',') || str.includes('"') || str.includes('\n') || str.includes('\r')) {
    return '"' + str.replace(/"/g, '""') + '"'
  }
  return str
}

// ===== 导出CSV文件 =====
function exportToCsv() {
  const selected = testCases.value.filter(c => selectedRowKeys.value.includes(c.test_id))
  if (selected.length === 0) {
    ElMessage.warning('没有可导出的用例')
    return
  }

  // CSV表头（固定表头）
  const headers = [
    '用例编号', '标题', '模块', '优先级', '测试类型',
    '前置条件', '测试步骤', '测试数据', '预期结果',
    '测试方法', '描述', '状态'
  ]

  // CSV数据行
  const rows = selected.map(c => [
    escapeCsvField(c.test_id),
    escapeCsvField(c.title),
    escapeCsvField(c.module),
    escapeCsvField(c.priority),
    escapeCsvField(c.test_type),
    escapeCsvField(c.preconditions),
    escapeCsvField(c.test_steps),
    escapeCsvField(c.test_data),
    escapeCsvField(c.expected_result),
    escapeCsvField(c.test_method),
    escapeCsvField(c.description),
    escapeCsvField(c.status)
  ].join(','))

  // 组装CSV内容（UTF-8 BOM确保Excel正确识别中文）
  const bom = '\uFEFF'
  const csvContent = bom + [headers.join(','), ...rows].join('\n')

  // 生成文件名
  const now = new Date()
  const timestamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}_${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}${String(now.getSeconds()).padStart(2, '0')}`
  const projectName = currentProject.value || 'unknown'
  const fileName = `测试用例_${projectName}_${timestamp}.csv`

  // 下载文件
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)

  ElMessage.success(`已导出 ${selected.length} 条测试用例为CSV文件`)
}

// ===== 确认保存（保存到数据库 + 可选导出CSV） =====
async function confirmSave() {
  // 先保存到数据库
  await executeSaveToDb()
  // 如果选择了导出CSV
  if (saveForm.value.exportFormat === 'csv') {
    // 延迟一下确保数据库保存完成后再导出
    setTimeout(() => exportToCsv(), 300)
  }
  saveDialogVisible.value = false
}

// ===== 删除测试用例 =====
async function handleDeleteCase(row: TestCase) {
  try {
    await ElMessageBox.confirm(
      `确定要彻底删除测试用例「${row.title}」吗？\n\n此操作将永久移除该用例及所有关联数据。\n此操作不可撤销！`,
      '删除确认',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch { return }

  isDeleting.value = true
  let backendDeleted = false
  try {
    // 调用后端硬删除API
    if (row.id) {
      try { await testcaseApi.hardDeleteLibrary(row.id); backendDeleted = true } catch { /* 后端不可用 */ }
    }
    // 从本地列表移除
    libraryCases.value = libraryCases.value.filter((c: any) => c.test_id !== row.test_id)
    // 清除选中
    selectedRowKeys.value = selectedRowKeys.value.filter(id => id !== row.test_id)

    // 删除后重新从后端加载数据，以获取编号重排后的最新数据
    if (backendDeleted && currentProject.value) {
      await loadFromBackendIfNeeded()
    }

    ElMessage.success(`测试用例「${row.title}」已删除，同模块用例编号已自动重排`)
  } catch {
    ElMessage.error('删除失败，请重试')
  } finally {
    isDeleting.value = false
  }
}

// ===== 批量删除 =====
async function handleBatchDelete() {
  if (selectedRowKeys.value.length === 0) {
    ElMessage.warning('请先勾选需要删除的测试用例')
    return
  }
  try {
    await ElMessageBox.confirm(
      `确定要彻底删除选中的 ${selectedRowKeys.value.length} 个测试用例吗？\n\n此操作不可撤销！删除后所有剩余用例编号将自动重排。`,
      '批量删除确认',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch { return }

  isDeleting.value = true
  try {
    const selected = testCases.value.filter(c => selectedRowKeys.value.includes(c.test_id))
    const ids = selected.map(c => c.id).filter((id): id is number => id !== undefined)
    if (ids.length > 0) {
      await testcaseApi.batchHardDeleteLibrary(ids)
    }
    // 重新加载以获取重排后的编号
    await loadFromBackendIfNeeded()
    selectedRowKeys.value = []
    tableRef.value?.clearSelection()
    ElMessage.success(`已删除 ${ids.length} 个测试用例，编号已全局重排`)
  } catch {
    ElMessage.error('批量删除失败')
  } finally {
    isDeleting.value = false
  }
}

// ===== 查看历史 =====
async function openHistory(row: TestCase) {
  if (!row.id) {
    ElMessage.warning('该用例尚未保存到数据库，请先保存后再查看历史')
    return
  }
  historyDialogVisible.value = true
  historyLoading.value = true
  historyRecords.value = []
  try {
    const res = await testcaseApi.getHistory(row.id) as any
    // 后端返回数组或 { audits: [...] } 格式
    historyRecords.value = Array.isArray(res) ? res : (res?.audits || [])
    if (historyRecords.value.length === 0) {
      ElMessage.info('该用例暂无历史记录')
    }
  } catch (e: any) {
    historyRecords.value = []
    const detail = e?.response?.data?.detail || '请确认用例已同步到数据库'
    ElMessage.warning(`获取历史记录失败：${detail}`)
  } finally {
    historyLoading.value = false
  }
}
</script>

<template>
  <div class="testcases-page">
    <!-- 项目/分类选择器 -->
    <div class="tc-toolbar">
      <div class="tc-toolbar-left">
        <span class="tc-label">当前项目：</span>
        <span v-if="currentProject" class="tc-project-badge">{{ currentProject }}</span>
        <span v-else class="tc-project-empty">未选择项目（请侧边栏选择或上传PRD文档）</span>
        <el-divider direction="vertical" />
        <span class="tc-label">测试分类：</span>
        <el-select v-model="testTypeKey" size="small" style="width:130px">
          <el-option v-for="t in testTypeOptions" :key="t.key" :label="t.label" :value="t.key" />
        </el-select>
        <el-divider direction="vertical" />
        <el-input
          v-model="keyword"
          size="small"
          placeholder="搜索编号/标题/模块..."
          clearable
          style="width:200px"
          :prefix-icon="Search"
          @clear="clearKeyword"
        />
        <template v-if="treeFilter">
          <el-divider direction="vertical" />
          <el-tag size="small" closable @close="clearTreeFilter">
            {{ treeFilter.module || testTypeOptions.find(t => t.key === treeFilter!.type)?.label }}
          </el-tag>
          <span class="tc-filter-count">({{ testCases.length }} 条)</span>
        </template>
      </div>
      <div class="tc-toolbar-right">
        <button type="button" class="tc-btn tc-btn-danger" :disabled="selectedRowKeys.length === 0 || !currentProject || isDeleting" @click="handleBatchDelete">
          <component :is="icons.DeleteIcon" class="tc-btn-icon" aria-hidden="true" />
          {{ isDeleting ? '删除中...' : `批量删除（${selectedRowKeys.length}）` }}
        </button>
        <button type="button" class="tc-btn tc-btn-primary" :disabled="selectedRowKeys.length === 0 || !currentProject || isSaving" @click="handleSaveSelected">
          <component :is="icons.DownloadIcon" class="tc-btn-icon" aria-hidden="true" />
          {{ isSaving ? '保存中...' : `保存选中测试用例（${selectedRowKeys.length}）` }}
        </button>
      </div>
    </div>

    <!-- 主内容区域：树形筛选 + 表格 -->
    <div class="tc-main">
      <!-- 左侧树形筛选 -->
      <div class="tc-tree-panel">
        <div class="tc-tree-header">
          <component :is="icons.SearchIcon" class="tc-tree-header-icon" />
          <span>模块筛选</span>
        </div>
        <el-tree
          :data="treeData"
          :props="{ children: 'children', label: 'label' }"
          node-key="id"
          :expand-on-click-node="false"
          :highlight-current="true"
          @node-click="handleTreeNodeClick"
          default-expand-all
        >
          <template #default="{ node, data }">
            <span class="tc-tree-node" :class="{ 'tc-tree-node-active': isTreeNodeActive(data) }">
              <component :is="data.children ? icons.FolderOpenIcon : icons.FileTextIcon" class="tc-tree-node-icon" />
              <span>{{ node.label }}</span>
            </span>
          </template>
        </el-tree>
      </div>

      <!-- 右侧表格 -->
      <div class="tc-table-wrap">
        <!-- 骨架屏加载 -->
        <div v-if="isLoading" class="tc-skeleton-table">
          <div v-for="i in 8" :key="i" class="tc-skeleton-row">
            <div class="tc-skeleton-cell" style="width:30px"></div>
            <div class="tc-skeleton-cell" style="width:90px"></div>
            <div class="tc-skeleton-cell" style="flex:1"></div>
            <div class="tc-skeleton-cell" style="width:80px"></div>
            <div class="tc-skeleton-cell" style="width:60px"></div>
            <div class="tc-skeleton-cell" style="width:140px"></div>
            <div class="tc-skeleton-cell" style="width:140px"></div>
            <div class="tc-skeleton-cell" style="width:130px"></div>
            <div class="tc-skeleton-cell" style="width:120px"></div>
          </div>
        </div>
        <el-table
          v-else
          ref="tableRef"
          :data="paginatedCases"
          border
          stripe
          @selection-change="handleSelectionChange"
          max-height="calc(100vh - 280px)"
        >
        <el-table-column type="selection" width="40" />
        <el-table-column prop="test_id" label="用例编号" width="110" />
        <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
        <el-table-column prop="module" label="模块" width="100" show-overflow-tooltip />
        <el-table-column label="优先级" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="priorityMap[row.priority] as any" size="small">{{ row.priority }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="preconditions" label="前置条件" width="150" show-overflow-tooltip />
        <el-table-column prop="test_steps" label="测试步骤" min-width="200" show-overflow-tooltip />
        <el-table-column prop="test_data" label="测试数据" min-width="160" show-overflow-tooltip />
        <el-table-column prop="expected_result" label="预期结果" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <button type="button" class="tc-cell-btn tc-cell-edit" @click="openEditDialog(row)">编辑</button>
            <button type="button" class="tc-cell-btn tc-cell-history" @click="openHistory(row)">历史</button>
            <button type="button" class="tc-cell-btn tc-cell-delete" :disabled="isDeleting" @click="handleDeleteCase(row)">删除</button>
          </template>
        </el-table-column>
      </el-table>
      <!-- 分页 -->
      <div v-if="!isLoading && testCases.length > 0" class="tc-pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="totalCount"
          layout="total, sizes, prev, pager, next, jumper"
          small
          background
        />
      </div>
      <div v-if="!isLoading && testCases.length === 0" class="tc-empty">
          {{ hasFilterApplied ? '当前筛选条件下无匹配结果，请调整搜索条件或清空筛选' : '暂无测试用例数据，请在测试生成页面上传PRD文档生成测试用例' }}
        </div>
      </div>
    </div>

    <!-- 编辑弹框 -->
    <el-dialog
      v-model="editDialogVisible"
      :title="editForm.id ? `编辑用例 - ${editForm.test_id}` : '新增用例'"
      width="650px"
      :close-on-click-modal="false"
      destroy-on-close
      @closed="cancelEdit"
    >
      <el-form :model="editForm" label-width="90px" size="small">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="用例编号">
              <el-input v-model="editForm.test_id" placeholder="如 TC-001" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="优先级">
              <el-select v-model="editForm.priority" style="width:100%">
                <el-option label="P0" value="P0" />
                <el-option label="P1" value="P1" />
                <el-option label="P2" value="P2" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标题">
          <el-input v-model="editForm.title" placeholder="请输入用例标题" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="模块">
              <el-input v-model="editForm.module" placeholder="如 基础组件" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="测试类型">
              <el-select v-model="editForm.test_type" style="width:100%">
                <el-option
                  v-for="t in testTypeOptions"
                  :key="t.key"
                  :label="t.label"
                  :value="t.label"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="测试方法">
              <el-select v-model="editForm.test_method" style="width:100%">
                <el-option label="等价类划分" value="等价类划分" />
                <el-option label="边界值分析" value="边界值分析" />
                <el-option label="错误推测法" value="错误推测法" />
                <el-option label="场景法" value="场景法" />
                <el-option label="因果图法" value="因果图法" />
                <el-option label="正交试验法" value="正交试验法" />
                <el-option label="状态迁移法" value="状态迁移法" />
                <el-option label="黑盒测试" value="黑盒测试" />
                <el-option label="白盒测试" value="白盒测试" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-select v-model="editForm.status" style="width:100%">
                <el-option label="草稿" value="草稿" />
                <el-option label="已生成" value="已生成" />
                <el-option label="已评审" value="已评审" />
                <el-option label="已通过" value="已通过" />
                <el-option label="已废弃" value="已废弃" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="前置条件">
          <el-input v-model="editForm.preconditions" type="textarea" :rows="2" placeholder="请输入前置条件" />
        </el-form-item>
        <el-form-item label="测试步骤">
          <el-input v-model="editForm.test_steps" type="textarea" :rows="3" placeholder="请输入测试步骤" />
        </el-form-item>
        <el-form-item label="测试数据">
          <el-input v-model="editForm.test_data" type="textarea" :rows="2" placeholder="请输入测试数据" />
        </el-form-item>
        <el-form-item label="预期结果">
          <el-input v-model="editForm.expected_result" type="textarea" :rows="2" placeholder="请输入预期结果" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editForm.description" type="textarea" :rows="2" placeholder="请输入用例描述" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="cancelEdit">取消</el-button>
        <el-button type="primary" @click="saveEdit" :loading="isSaving">保存</el-button>
      </template>
    </el-dialog>

    <!-- 保存弹框 -->
    <el-dialog
      v-model="saveDialogVisible"
      title="保存选中测试用例"
      width="520px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form :model="saveForm" label-width="90px" size="small">
        <el-form-item label="选中用例数">
          <el-tag type="info" size="small">{{ selectedRowKeys.length }} 条</el-tag>
        </el-form-item>
        <el-form-item label="版本说明">
          <el-input
            v-model="saveForm.description"
            type="textarea"
            :rows="2"
            placeholder="可选：输入本次保存的版本说明或备注信息"
          />
        </el-form-item>
        <el-form-item label="导出格式">
          <el-radio-group v-model="saveForm.exportFormat">
            <el-radio value="csv">CSV文件（推荐，Excel兼容）</el-radio>
            <el-radio value="none">仅保存，不导出</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-alert
          v-if="saveForm.exportFormat === 'csv'"
          title="CSV导出说明"
          type="info"
          :closable="false"
          show-icon
          style="margin-top:8px"
        >
          <template #default>
            <p style="margin:0;font-size:12px;line-height:1.6">
              将导出包含以下字段的CSV文件：用例编号、标题、模块、优先级、测试类型、前置条件、测试步骤、测试数据、预期结果、测试方法、描述、状态。<br/>
              文件采用UTF-8 BOM编码，Excel可直接打开，中文不会乱码。
            </p>
          </template>
        </el-alert>
      </el-form>
      <template #footer>
        <el-button @click="saveDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmSave" :loading="isSaving">
          {{ isSaving ? '保存中...' : '确认保存并导出' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 历史记录弹框 -->
    <el-dialog
      v-model="historyDialogVisible"
      title="版本历史"
      width="700px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div v-if="historyLoading" class="tc-loading">
        <el-icon class="tc-loading-icon is-loading"><component :is="icons.RefreshIcon" /></el-icon>
        <span>加载中...</span>
      </div>
      <el-table v-else :data="historyRecords" border stripe max-height="400px">
        <el-table-column prop="action" label="操作" width="80">
          <template #default="{ row }">
            <el-tag :type="row.action === 'create' ? 'success' : row.action === 'update' ? 'warning' : 'danger'" size="small">
              {{ row.action === 'create' ? '创建' : row.action === 'update' ? '更新' : '删除' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="操作人" width="100" />
        <el-table-column prop="created_at" label="操作时间" width="170">
          <template #default="{ row }">
            {{ row.created_at ? new Date(row.created_at).toLocaleString() : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="IP" width="130" show-overflow-tooltip />
        <el-table-column label="变更详情" min-width="200">
          <template #default="{ row }">
            <div v-if="row.action === 'update' && row.changes" class="tc-history-changes">
              <span v-for="(change, key) in row.changes" :key="key" class="tc-history-change-item">
                <strong>{{ key }}</strong>: {{ change.old }} → {{ change.new }}
              </span>
            </div>
            <span v-else-if="row.action === 'create'">创建测试用例</span>
            <span v-else>删除测试用例</span>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!historyLoading && historyRecords.length === 0" class="tc-empty">暂无历史记录</div>
    </el-dialog>
  </div>
</template>

<style scoped>
.testcases-page {
  padding: 24px;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #F4F7FA;
  font-family: -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
}

.tc-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border: 1px solid #E8ECF1;
  border-radius: 10px;
  padding: 12px 20px;
  margin-bottom: 16px;
}

.tc-toolbar-left { display: flex; align-items: center; gap: 8px; }
.tc-toolbar-right { display: flex; align-items: center; gap: 10px; }

.tc-label { font-size: 13px; color: #4A5568; font-weight: 500; }
.tc-project-badge {
  display: inline-flex; align-items: center; padding: 2px 10px;
  background: #E8EDF5; color: #2B4870; border-radius: 12px;
  font-size: 13px; font-weight: 600;
}
.tc-project-empty { font-size: 13px; color: #8896A7; font-style: italic; }

.tc-btn {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 7px 16px; border: 1px solid #D1D7E0; border-radius: 8px;
  font-size: 13px; font-weight: 500; cursor: pointer; transition: all 0.2s;
  background: #fff; color: #4A5568;
}
.tc-btn:hover { border-color: #2B4870; color: #2B4870; }
.tc-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.tc-btn-primary { background: #2B4870; color: #fff; border-color: #2B4870; }
.tc-btn-primary:hover { background: #1E3454; border-color: #1E3454; color: #fff; }
.tc-btn-save { background: #fff; color: #2B4870; border-color: #2B4870; }
.tc-btn-save:hover { background: #F0F4F9; }
.tc-btn-danger { background: #FDF2F2; color: #D1453B; border-color: #F4C7C3; }
.tc-btn-danger:hover { background: #FBE7E5; border-color: #D1453B; }
.tc-btn-danger:disabled { opacity: 0.5; cursor: not-allowed; }
.tc-btn-icon { width: 15px; height: 15px; flex-shrink: 0; }

.tc-filter-count { font-size: 12px; color: #8896A7; }

.tc-main { flex: 1; display: flex; gap: 16px; min-height: 0; }

.tc-tree-panel {
  width: 220px; min-width: 220px;
  background: #fff; border: 1px solid #E8ECF1; border-radius: 10px;
  display: flex; flex-direction: column; overflow: hidden;
}
.tc-tree-header {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 16px; font-size: 13px; font-weight: 600;
  color: #2B4870; border-bottom: 1px solid #E8ECF1;
  background: #F8FAFC;
}
.tc-tree-header-icon { width: 16px; height: 16px; color: #2B4870; }
.tc-tree-node { display: flex; align-items: center; gap: 6px; font-size: 13px; }
.tc-tree-node-icon { width: 15px; height: 15px; color: #8896A7; flex-shrink: 0; }
.tc-tree-node-active { color: #2B4870; font-weight: 600; }
.tc-tree-node-active .tc-tree-node-icon { color: #2B4870; }

.tc-table-wrap { flex: 1; background: #fff; border-radius: 10px; border: 1px solid #E8ECF1; overflow: auto; }

/* Skeleton Table Loading */
.tc-skeleton-table {
  padding: 8px;
  background: white;
  border-radius: 6px;
  border: 1px solid #e5e7eb;
}

.tc-skeleton-row {
  display: flex;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #f3f4f6;
  align-items: center;
}

.tc-skeleton-row:last-child {
  border-bottom: none;
}

.tc-skeleton-cell {
  height: 16px;
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  border-radius: 4px;
  animation: tc-shimmer 1.5s ease-in-out infinite;
}

@keyframes tc-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.tc-pagination {
  display: flex;
  justify-content: center;
  padding: 16px;
  background: white;
  border-top: 1px solid #f3f4f6;
}

.tc-empty { padding: 40px; text-align: center; color: #8896A7; font-size: 14px; }

.tc-cell-btn {
  padding: 3px 10px; border: none; border-radius: 4px;
  font-size: 12px; cursor: pointer; margin-right: 4px;
}
.tc-cell-save { background: #2B4870; color: #fff; }
.tc-cell-save:hover { background: #1E3454; }
.tc-cell-cancel { background: #F0F0F0; color: #666; }
.tc-cell-cancel:hover { background: #E0E0E0; }
.tc-cell-edit { background: #409EFF; color: #fff; }
.tc-cell-edit:hover { background: #337ECC; }
.tc-cell-history { background: #E6A23C; color: #fff; }
.tc-cell-history:hover { background: #CF9236; }
.tc-cell-delete { background: #F56C6C; color: #fff; }
.tc-cell-delete:hover { background: #E04545; }
.tc-cell-delete:disabled { opacity: 0.5; cursor: not-allowed; }
.tc-cell-hint { color: #8896A7; font-size: 12px; cursor: pointer; }
.tc-cell-hint:hover { color: #2B4870; text-decoration: underline; }

.tc-history-changes {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.tc-history-change-item {
  font-size: 12px;
  color: #4A5568;
  line-height: 1.5;
}
.tc-history-change-item strong {
  color: #2B4870;
}

.tc-project-prompt {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  color: #8896A7; gap: 8px;
}
.tc-prompt-icon { width: 48px; height: 48px; color: #C8D0DB; }
.tc-prompt-sub { font-size: 13px; }
</style>