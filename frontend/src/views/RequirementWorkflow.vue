<template>
  <div class="workflow-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>AI 需求分析与测试用例生成</h2>
      <p class="subtitle">上传 UI 原型图/需求文档 → 测试点思维导图 → 主/子功能划分 → 生成测试用例</p>
    </div>

    <!-- Step 1: 需求上传 -->
    <el-card class="step-card" shadow="hover">
      <template #header>
        <div class="step-header">
          <el-tag type="primary" size="large">Step 1</el-tag>
          <span class="step-title">上传需求资料</span>
        </div>
      </template>

      <div class="upload-area">
        <el-upload
          ref="uploadRef"
          class="file-upload"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".png,.jpg,.jpeg,.webp,.gif,.bmp,.pdf,.docx,.md,.txt"
          :on-change="handleFileChange"
          :on-remove="handleFileRemove"
          :disabled="uploading"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            将 UI 原型图或需求文档拖到此处，或<em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
              支持图片(png/jpg/webp等)、PDF、Word、Markdown、TXT，单文件不超过 20MB
            </div>
          </template>
        </el-upload>

        <el-divider>或者</el-divider>

        <div class="text-input-area">
          <el-input
            v-model="requirementText"
            type="textarea"
            :rows="6"
            placeholder="直接粘贴需求文本内容..."
            :disabled="uploading"
          />
          <el-button
            type="primary"
            :loading="uploading"
            :disabled="!requirementText.trim()"
            @click="startTextAnalysis"
            style="margin-top: 12px"
          >
            <el-icon><VideoPlay /></el-icon> 开始分析
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- Step 2: 测试点思维导图 -->
    <el-card class="step-card" shadow="hover" v-if="mindMap">
      <template #header>
        <div class="step-header">
          <el-tag type="warning" size="large">Step 2</el-tag>
          <span class="step-title">测试点思维导图</span>
          <span class="step-hint">在线增删改查，修改后请点击"保存修改"</span>
          <el-button
            type="primary"
            size="small"
            style="margin-left: auto"
            :loading="generating"
            @click="generateCases"
          >
            基于思维导图生成测试用例
          </el-button>
        </div>
      </template>

      <MindMapEditor
        :mindmap-data="mindMap"
        :readonly="false"
        @save="handleMindMapSave"
      />
    </el-card>

    <!-- Step 3: 测试用例表格 -->
    <el-card class="step-card" shadow="hover" v-if="testCases.length > 0">
      <template #header>
        <div class="step-header">
          <el-tag type="danger" size="large">Step 3</el-tag>
          <span class="step-title">测试用例</span>
          <el-tag>{{ testCases.length }} 条</el-tag>
          <el-button
            type="primary"
            size="small"
            style="margin-left: auto"
            @click="openAddCase"
          >
            <el-icon><Plus /></el-icon> 新增用例
          </el-button>
          <el-button size="small" :loading="generating" @click="generateCases">重新生成</el-button>
        </div>
      </template>

      <div class="testcase-list">
        <el-table :data="testCases" stripe border style="width: 100%" max-height="640">
          <el-table-column prop="case_no" label="编号" width="90" fixed="left" />
          <el-table-column prop="main_function" label="主功能" width="130" show-overflow-tooltip />
          <el-table-column prop="sub_function" label="子功能" width="130" show-overflow-tooltip />
          <el-table-column prop="priority" label="优先级" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="getPriorityType(row.priority)" size="small">{{ row.priority }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="title" label="用例标题" min-width="200" show-overflow-tooltip />
          <el-table-column prop="preconditions" label="预设条件" min-width="140" show-overflow-tooltip />
          <el-table-column label="测试步骤" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.steps && row.steps.length">{{ row.steps.length }}步：{{ row.steps.join('；') }}</span>
              <span v-else>-</span>
            </template>
          </el-table-column>
          <el-table-column prop="expected_result" label="预期结果" min-width="160" show-overflow-tooltip />
          <el-table-column label="测试结果" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="getResultType(row.test_result)" size="small">{{ row.test_result }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="130" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openEditCase(row)">编辑</el-button>
              <el-button link type="danger" size="small" @click="deleteCase(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <!-- 测试用例编辑对话框 -->
    <el-dialog
      v-model="caseDialogVisible"
      :title="caseMode === 'add' ? '新增测试用例' : '编辑测试用例'"
      width="720px"
      destroy-on-close
    >
      <el-form :model="caseForm" label-width="90px" label-position="right">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="用例编号">
              <el-input v-model="caseForm.case_no" placeholder="留空自动生成" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="优先级">
              <el-select v-model="caseForm.priority" style="width: 100%">
                <el-option label="P0 - 最高" value="P0" />
                <el-option label="P1 - 高" value="P1" />
                <el-option label="P2 - 中" value="P2" />
                <el-option label="P3 - 低" value="P3" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="主功能">
              <el-input v-model="caseForm.main_function" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="子功能">
              <el-input v-model="caseForm.sub_function" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="用例标题" required>
          <el-input v-model="caseForm.title" placeholder="请输入用例标题" />
        </el-form-item>
        <el-form-item label="预设条件">
          <el-input v-model="caseForm.preconditions" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="测试步骤">
          <el-input v-model="caseForm.stepsText" type="textarea" :rows="4" placeholder="每行一个步骤" />
        </el-form-item>
        <el-form-item label="预期结果">
          <el-input v-model="caseForm.expected_result" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="测试结果">
          <el-select v-model="caseForm.test_result" style="width: 100%">
            <el-option label="未执行" value="未执行" />
            <el-option label="通过" value="通过" />
            <el-option label="失败" value="失败" />
            <el-option label="阻塞" value="阻塞" />
            <el-option label="跳过" value="跳过" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="caseDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingCase" @click="saveCase">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { UploadFilled, VideoPlay, Plus } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { workflowApi, type WorkflowTestCase } from '@/api/workflow'
import MindMapEditor from '@/components/MindMapEditor.vue'

// 上传与状态
const uploadRef = ref()
const uploading = ref(false)
const generating = ref(false)
const requirementText = ref('')

const analysisId = ref('')
const mindMap = ref<any>(null)
const testCases = ref<WorkflowTestCase[]>([])

// 文件上传
function handleFileChange(file: any) {
  if (!file.raw) return
  uploading.value = true
  workflowApi.upload(file.raw)
    .then(handleUploadResponse)
    .catch(err => ElMessage.error('上传分析失败: ' + (err.response?.data?.detail || err.message)))
    .finally(() => { uploading.value = false })
}

function handleFileRemove() {
  uploadRef.value?.clearFiles()
}

// 文本分析
function startTextAnalysis() {
  if (!requirementText.value.trim()) return
  uploading.value = true
  workflowApi.analyzeText(requirementText.value)
    .then(handleUploadResponse)
    .catch(err => ElMessage.error('分析失败: ' + (err.response?.data?.detail || err.message)))
    .finally(() => { uploading.value = false })
}

function handleUploadResponse(res: any) {
  if (!res.success) {
    ElMessage.error(res.message || '分析失败')
    return
  }
  analysisId.value = res.analysis_id || ''
  mindMap.value = res.data?.mind_map || null
  testCases.value = []
  ElMessage.success('测试点梳理完成，请查看并调整思维导图')
}

// 思维导图保存
async function handleMindMapSave(rootNode: any) {
  if (!analysisId.value) return
  try {
    const res = await workflowApi.saveMindmap(analysisId.value, { root_node: rootNode })
    if (res.success) {
      ElMessage.success('思维导图已保存')
      if (res.data?.mind_map) {
        mindMap.value = res.data.mind_map
      }
    } else {
      ElMessage.error(res.message || '保存失败')
    }
  } catch (err: any) {
    ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message))
  }
}

// 生成测试用例
function generateCases() {
  if (!analysisId.value) return
  generating.value = true
  workflowApi.generateTestcases(analysisId.value)
    .then(res => {
      if (res.success) {
        testCases.value = res.data?.test_cases || []
        ElMessage.success(`已生成 ${testCases.value.length} 条测试用例`)
      } else {
        ElMessage.error(res.message || '生成失败')
      }
    })
    .catch(err => ElMessage.error('生成失败: ' + (err.response?.data?.detail || err.message)))
    .finally(() => { generating.value = false })
}

// ==================== 测试用例 CRUD ====================
const caseDialogVisible = ref(false)
const caseMode = ref<'add' | 'edit'>('add')
const savingCase = ref(false)
const editingCaseId = ref<number | null>(null)

const caseForm = reactive({
  case_no: '',
  main_function: '',
  sub_function: '',
  priority: 'P2',
  title: '',
  preconditions: '',
  stepsText: '',
  expected_result: '',
  test_result: '未执行'
})

function resetCaseForm() {
  caseForm.case_no = ''
  caseForm.main_function = ''
  caseForm.sub_function = ''
  caseForm.priority = 'P2'
  caseForm.title = ''
  caseForm.preconditions = ''
  caseForm.stepsText = ''
  caseForm.expected_result = ''
  caseForm.test_result = '未执行'
}

function openAddCase() {
  caseMode.value = 'add'
  editingCaseId.value = null
  resetCaseForm()
  caseDialogVisible.value = true
}

function openEditCase(row: WorkflowTestCase) {
  caseMode.value = 'edit'
  editingCaseId.value = row.id ?? null
  caseForm.case_no = row.case_no || ''
  caseForm.main_function = row.main_function || ''
  caseForm.sub_function = row.sub_function || ''
  caseForm.priority = row.priority || 'P2'
  caseForm.title = row.title || ''
  caseForm.preconditions = row.preconditions || ''
  caseForm.stepsText = (row.steps || []).join('\n')
  caseForm.expected_result = row.expected_result || ''
  caseForm.test_result = row.test_result || '未执行'
  caseDialogVisible.value = true
}

function buildCasePayload() {
  return {
    case_no: caseForm.case_no.trim() || undefined,
    main_function: caseForm.main_function,
    sub_function: caseForm.sub_function,
    priority: caseForm.priority,
    title: caseForm.title,
    preconditions: caseForm.preconditions,
    steps: caseForm.stepsText.split('\n').map(s => s.trim()).filter(s => s.length > 0),
    expected_result: caseForm.expected_result,
    test_result: caseForm.test_result
  }
}

function saveCase() {
  if (!caseForm.title.trim()) {
    ElMessage.warning('请输入用例标题')
    return
  }
  if (!analysisId.value) return
  savingCase.value = true

  const payload = buildCasePayload()
  const promise = caseMode.value === 'add'
    ? workflowApi.createTestcase(analysisId.value, payload)
    : workflowApi.updateTestcase(editingCaseId.value!, payload)

  promise
    .then(() => {
      ElMessage.success(caseMode.value === 'add' ? '用例已新增' : '用例已更新')
      caseDialogVisible.value = false
      return workflowApi.listTestcases(analysisId.value)
    })
    .then(res => {
      if (res.success) testCases.value = res.data?.test_cases || []
    })
    .catch(err => ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message)))
    .finally(() => { savingCase.value = false })
}

function deleteCase(row: WorkflowTestCase) {
  ElMessageBox.confirm(`确定删除用例「${row.title}」吗？`, '确认删除', { type: 'warning' })
    .then(() => workflowApi.deleteTestcase(row.id!))
    .then(res => {
      if (res.success) {
        ElMessage.success('用例已删除')
        return workflowApi.listTestcases(analysisId.value)
      } else {
        ElMessage.error(res.message || '删除失败')
        return null
      }
    })
    .then(res => {
      if (res && res.success) testCases.value = res.data?.test_cases || []
    })
    .catch(() => {})
}

// 工具函数
function getPriorityType(priority: string) {
  const map: Record<string, any> = { P0: 'danger', P1: 'warning', P2: 'info', P3: '' }
  return map[priority] || 'info'
}

function getResultType(result: string) {
  const map: Record<string, any> = { 通过: 'success', 失败: 'danger', 阻塞: 'warning', 跳过: 'info', 未执行: '' }
  return map[result] || 'info'
}
</script>

<style scoped>
.workflow-page {
  max-width: 1400px;
  margin: 0 auto;
  padding: 24px;
  min-height: 100vh;
  background: #f0f2f5;
}

.page-header {
  text-align: center;
  margin-bottom: 32px;
}

.page-header h2 {
  font-size: 28px;
  color: #303133;
  margin: 0 0 8px 0;
}

.subtitle {
  color: #909399;
  font-size: 14px;
  margin: 0;
}

.step-card {
  margin-bottom: 16px;
}

.step-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.step-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.step-hint {
  color: #909399;
  font-size: 13px;
}

.upload-area {
  padding: 16px 0;
}

.file-upload {
  width: 100%;
}

.text-input-area {
  margin-top: 16px;
}

.testcase-list {
  margin-top: 12px;
}

:deep(.el-upload-dragger) {
  padding: 40px;
}
</style>