<template>
  <div class="cases-page">
    <header class="page-header">
      <h1>AI 生成用例</h1>
      <p>按测试点追溯的用例列表，支持筛选、编辑、软删除</p>
    </header>

    <el-card shadow="never">
      <div class="filters">
        <el-input
          v-model="filters.keyword"
          placeholder="搜索标题/编号"
          clearable
          class="filter-item"
          aria-label="关键词"
          @keyup.enter="reload(1)"
        />
        <el-select v-model="filters.priority" placeholder="优先级" clearable class="filter-item" aria-label="优先级">
          <el-option v-for="item in ['P0', 'P1', 'P2', 'P3']" :key="item" :label="item" :value="item" />
        </el-select>
        <el-select v-model="filters.needsReview" placeholder="复核状态" clearable class="filter-item" aria-label="复核状态">
          <el-option label="待复核" value="true" />
          <el-option label="无需复核" value="false" />
        </el-select>
        <el-button type="primary" @click="reload(1)">查询</el-button>
        <el-button :disabled="!selectedIds.length" type="danger" plain @click="handleBatchDelete">
          批量删除（{{ selectedIds.length }}）
        </el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="rows"
        border
        stripe
        row-key="id"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="46" />
        <el-table-column prop="case_no" label="编号" width="100" />
        <el-table-column prop="main_function" label="主功能" width="120" />
        <el-table-column prop="sub_function" label="子功能" width="120" />
        <el-table-column prop="priority" label="优先级" width="86">
          <template #default="{ row }">
            <el-tag size="small" :type="row.priority === 'P0' ? 'danger' : row.priority === 'P1' ? 'warning' : 'info'">
              {{ row.priority }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="用例标题" min-width="220" show-overflow-tooltip />
        <el-table-column prop="test_point_id" label="测试点" width="130" show-overflow-tooltip />
        <el-table-column label="复核" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.needs_review" size="small" type="warning">待复核</el-tag>
            <span v-else class="muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="test_result" label="测试结果" width="100" />
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          layout="total, prev, pager, next"
          :total="total"
          :page-size="filters.page_size"
          :current-page="filters.page"
          @current-change="reload"
        />
      </div>
    </el-card>

    <el-dialog v-model="editVisible" title="编辑用例" width="640px">
      <el-form label-width="88px">
        <el-form-item label="标题">
          <el-input v-model="editForm.title" />
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="editForm.priority">
            <el-option v-for="item in ['P0', 'P1', 'P2', 'P3']" :key="item" :label="item" :value="item" />
          </el-select>
        </el-form-item>
        <el-form-item label="前置条件">
          <el-input v-model="editForm.preconditions" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="步骤">
          <el-input
            v-model="editForm.stepsText"
            type="textarea"
            :rows="5"
            placeholder="每行一个步骤"
          />
        </el-form-item>
        <el-form-item label="预期结果">
          <el-input v-model="editForm.expected_result" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="复核状态">
          <el-switch v-model="editForm.needs_review" active-text="待复核" inactive-text="已确认" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** AI 生成用例管理（P4-6） */
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  batchDeleteWorkflowCases,
  deleteWorkflowCase,
  listWorkflowCases,
  updateWorkflowCase,
  type WorkflowCase
} from '@/api/workflowCases'

const route = useRoute()
const loading = ref(false)
const saving = ref(false)
const rows = ref<WorkflowCase[]>([])
const total = ref(0)
const selectedIds = ref<number[]>([])

const filters = reactive({
  keyword: '',
  priority: '',
  needsReview: '',
  analysis_id: (route.query.analysis_id as string) || '',
  page: 1,
  page_size: 20
})

const editVisible = ref(false)
const editId = ref(0)
const editForm = reactive({
  title: '',
  priority: 'P1',
  preconditions: '',
  stepsText: '',
  expected_result: '',
  needs_review: false
})

async function reload(page = filters.page) {
  filters.page = page
  loading.value = true
  try {
    const data = await listWorkflowCases({
      analysis_id: filters.analysis_id || undefined,
      keyword: filters.keyword || undefined,
      priority: filters.priority || undefined,
      needs_review: filters.needsReview === '' ? undefined : filters.needsReview === 'true',
      page: filters.page,
      page_size: filters.page_size
    })
    rows.value = data.items
    total.value = data.total
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '加载用例失败')
  } finally {
    loading.value = false
  }
}

function onSelectionChange(selection: WorkflowCase[]) {
  selectedIds.value = selection.map((item) => item.id)
}

function openEdit(row: WorkflowCase) {
  editId.value = row.id
  editForm.title = row.title
  editForm.priority = row.priority
  editForm.preconditions = row.preconditions || ''
  editForm.stepsText = (row.steps || []).join('\n')
  editForm.expected_result = row.expected_result || ''
  editForm.needs_review = row.needs_review
  editVisible.value = true
}

async function handleSave() {
  if (!editForm.title.trim()) {
    ElMessage.warning('标题不能为空')
    return
  }
  saving.value = true
  try {
    await updateWorkflowCase(editId.value, {
      title: editForm.title.trim(),
      priority: editForm.priority,
      preconditions: editForm.preconditions,
      steps: editForm.stepsText.split('\n').map((line) => line.trim()).filter(Boolean),
      expected_result: editForm.expected_result,
      needs_review: editForm.needs_review
    })
    ElMessage.success('已保存')
    editVisible.value = false
    await reload()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function handleDelete(row: WorkflowCase) {
  try {
    await ElMessageBox.confirm(`确认删除用例「${row.title}」？`, '删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await deleteWorkflowCase(row.id)
    ElMessage.success('已删除')
    await reload()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '删除失败')
  }
}

async function handleBatchDelete() {
  try {
    await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 条用例？`, '批量删除', { type: 'warning' })
  } catch {
    return
  }
  try {
    const data = await batchDeleteWorkflowCases(selectedIds.value)
    ElMessage.success(`已删除 ${data.deleted} 条`)
    selectedIds.value = []
    await reload()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '批量删除失败')
  }
}

onMounted(() => reload(1))
</script>

<style scoped>
.cases-page {
  padding: 20px;
  max-width: 1280px;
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

.filters {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.filter-item {
  width: 180px;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.muted {
  color: #9ca3af;
}
</style>
