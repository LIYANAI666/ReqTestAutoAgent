<template>
  <div class="workflow-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>AI 需求深度分析与测试用例生成</h2>
      <p class="subtitle">上传PDF需求文档 → 自动分析 → 思维导图编辑 → 测试用例生成 → 迭代优化</p>
    </div>

    <!-- 迭代进度条 -->
    <div class="iteration-progress" v-if="workflowState.analysisId">
      <el-steps :active="workflowState.currentIteration" finish-status="success" align-center>
        <el-step title="迭代一" description="初始分析" />
        <el-step title="迭代二" description="深度优化" />
        <el-step title="迭代三" description="精炼完善" />
      </el-steps>
      <div class="progress-info">
        <el-tag :type="workflowState.status === 'completed' ? 'success' : 'info'">
          当前状态: {{ statusLabels[workflowState.status] || workflowState.status }}
        </el-tag>
        <span v-if="workflowState.qualityScore !== undefined" class="quality-score">
          质量评分: {{ (workflowState.qualityScore * 100).toFixed(0) }}%
        </span>
      </div>
    </div>

    <!-- Step 1: 需求上传 -->
    <el-card class="step-card" shadow="hover">
      <template #header>
        <div class="step-header">
          <el-tag type="primary" size="large">Step 1</el-tag>
          <span class="step-title">上传需求文档</span>
        </div>
      </template>

      <div class="upload-area">
        <!-- PDF上传 -->
        <el-upload
          ref="uploadRef"
          class="pdf-upload"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".pdf"
          :on-change="handleFileChange"
          :on-remove="handleFileRemove"
          :disabled="uploading"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            将PDF需求文档拖到此处，或<em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">支持 PDF 格式的需求文档，单文件不超过 20MB</div>
          </template>
        </el-upload>

        <el-divider>或者</el-divider>

        <!-- 文本输入 -->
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

    <!-- Step 2: 需求分析结果 -->
    <el-card class="step-card" shadow="hover" v-if="workflowState.analysisResult">
      <template #header>
        <div class="step-header">
          <el-tag type="success" size="large">Step 2</el-tag>
          <span class="step-title">需求分析结果</span>
          <el-tag v-if="workflowState.qualityScore" type="warning">
            质量评分 {{ (workflowState.qualityScore * 100).toFixed(0) }}%
          </el-tag>
        </div>
      </template>

      <!-- 文档摘要 -->
      <el-alert
        :title="workflowState.analysisResult.document_summary"
        type="info"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
      />

      <!-- 需求分类统计 -->
      <el-row :gutter="16" class="needs-summary">
        <el-col :span="4" v-for="stat in needStats" :key="stat.label">
          <el-statistic :title="stat.label" :value="stat.count">
            <template #suffix>
              <el-tag :type="stat.type" size="small">{{ stat.percent }}%</el-tag>
            </template>
          </el-statistic>
        </el-col>
      </el-row>

      <!-- 需求详情标签页 -->
      <el-tabs type="border-card" class="needs-tabs">
        <el-tab-pane v-for="tab in needTabs" :key="tab.key">
          <template #label>
            {{ tab.label }} <el-badge :value="tab.count" :type="tab.badgeType" />
          </template>
          <div class="needs-list">
            <el-collapse accordion>
              <el-collapse-item
                v-for="need in tab.needs"
                :key="need.need_id"
                :title="`${need.need_id}: ${need.description}`"
              >
                <el-descriptions :column="2" border size="small">
                  <el-descriptions-item label="优先级">
                    <el-tag :type="getPriorityType(need.priority)">{{ need.priority }}</el-tag>
                  </el-descriptions-item>
                  <el-descriptions-item label="关联模块">
                    <el-tag v-for="m in need.related_modules" :key="m" size="small">{{ m }}</el-tag>
                  </el-descriptions-item>
                  <el-descriptions-item label="验收标准" :span="2">
                    <ul><li v-for="ac in need.acceptance_criteria" :key="ac">{{ ac }}</li></ul>
                  </el-descriptions-item>
                  <el-descriptions-item label="风险" :span="2">
                    <el-tag v-for="r in need.risks" :key="r" type="danger" size="small" style="margin: 2px">{{ r }}</el-tag>
                  </el-descriptions-item>
                  <el-descriptions-item label="测试点" :span="2">
                    <el-tag v-for="tp in need.test_points" :key="tp" size="small" style="margin: 2px">{{ tp }}</el-tag>
                  </el-descriptions-item>
                </el-descriptions>
              </el-collapse-item>
            </el-collapse>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- Step 3: 思维导图编辑 -->
    <el-card class="step-card" shadow="hover" v-if="workflowState.mindMap">
      <template #header>
        <div class="step-header">
          <el-tag type="warning" size="large">Step 3</el-tag>
          <span class="step-title">测试点思维导图</span>
          <span class="step-hint">拖拽调整结构，点击节点查看详情，右键编辑</span>
        </div>
      </template>

      <MindMapEditor
        :mindmap-data="workflowState.mindMap"
        :readonly="false"
        @save="handleMindMapSave"
      />
    </el-card>

    <!-- Step 4: 测试用例生成 -->
    <el-card class="step-card" shadow="hover" v-if="workflowState.testCases.length > 0">
      <template #header>
        <div class="step-header">
          <el-tag type="danger" size="large">Step 4</el-tag>
          <span class="step-title">生成的测试用例</span>
          <el-tag>{{ workflowState.testCases.length }} 条</el-tag>
          <el-button
            type="primary"
            size="small"
            :loading="regenerating"
            @click="regenerateCases"
            style="margin-left: auto"
          >
            重新生成
          </el-button>
        </div>
      </template>

      <!-- 测试方法选择 -->
      <div class="test-method-selector" v-if="showMethodSelector">
        <span class="method-label">选择测试方法：</span>
        <el-checkbox-group v-model="selectedMethods">
          <el-checkbox
            v-for="method in availableMethods"
            :key="method.value"
            :label="method.value"
            :value="method.value"
          >
            {{ method.name }}
          </el-checkbox>
        </el-checkbox-group>
        <el-button size="small" type="primary" @click="applyMethodFilter">应用</el-button>
      </div>

      <!-- 测试用例列表 -->
      <div class="testcase-list">
        <el-table :data="workflowState.testCases" stripe border style="width: 100%" max-height="600">
          <el-table-column type="index" width="50" label="#" />
          <el-table-column prop="test_id" label="ID" width="140" />
          <el-table-column prop="title" label="测试用例标题" min-width="200" show-overflow-tooltip />
          <el-table-column prop="test_method" label="测试方法" width="120">
            <template #default="{ row }">
              <el-tag size="small">{{ methodLabels[row.test_method] || row.test_method }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="priority" label="优先级" width="80">
            <template #default="{ row }">
              <el-tag :type="getPriorityType(row.priority)" size="small">{{ row.priority }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="module" label="模块" width="120" />
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="showCaseDetail(row)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <!-- Step 5: 迭代反馈 -->
    <el-card class="step-card" shadow="hover" v-if="canSubmitFeedback">
      <template #header>
        <div class="step-header">
          <el-tag type="info" size="large">Step 5</el-tag>
          <span class="step-title">迭代反馈</span>
          <span class="step-hint">
            剩余迭代次数: {{ 3 - workflowState.currentIteration }}
          </span>
        </div>
      </template>

      <el-form :model="feedbackForm" label-width="120px">
        <el-form-item label="满意度评分">
          <el-rate v-model="feedbackForm.rating" :max="5" show-text />
        </el-form-item>
        <el-form-item label="具体问题">
          <el-select
            v-model="feedbackForm.specificIssues"
            multiple
            filterable
            allow-create
            placeholder="选择或输入具体问题"
          >
            <el-option label="需求分析遗漏" value="需求分析遗漏" />
            <el-option label="隐性需求不足" value="隐性需求不足" />
            <el-option label="边界条件不全" value="边界条件不全" />
            <el-option label="异常场景缺失" value="异常场景缺失" />
            <el-option label="测试用例覆盖不足" value="测试用例覆盖不足" />
            <el-option label="测试方法不准确" value="测试方法不准确" />
            <el-option label="思维导图结构不合理" value="思维导图结构不合理" />
            <el-option label="优先级标注错误" value="优先级标注错误" />
          </el-select>
        </el-form-item>
        <el-form-item label="期望改进">
          <el-select
            v-model="feedbackForm.desiredImprovements"
            multiple
            filterable
            allow-create
            placeholder="选择或输入期望的改进方向"
          >
            <el-option label="补充更多边界条件" value="补充更多边界条件" />
            <el-option label="增加异常场景覆盖" value="增加异常场景覆盖" />
            <el-option label="增强非功能性测试" value="增强非功能性测试" />
            <el-option label="优化测试用例步骤" value="优化测试用例步骤" />
            <el-option label="提高分析准确性" value="提高分析准确性" />
            <el-option label="扩展测试方法应用" value="扩展测试方法应用" />
          </el-select>
        </el-form-item>
        <el-form-item label="详细反馈">
          <el-input
            v-model="feedbackForm.feedback"
            type="textarea"
            :rows="4"
            placeholder="请输入详细的反馈意见，系统将基于此进行下一轮优化..."
          />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            :loading="submittingFeedback"
            :disabled="!feedbackForm.feedback.trim()"
            @click="submitFeedback"
          >
            <el-icon><RefreshRight /></el-icon>
            提交反馈并开始下一轮迭代
          </el-button>
          <el-button v-if="workflowState.currentIteration >= 3" type="success" @click="finishWorkflow">
            完成迭代
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 测试用例详情对话框 -->
    <el-dialog v-model="caseDetailVisible" title="测试用例详情" width="600px">
      <template v-if="currentCase">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="ID">{{ currentCase.test_id }}</el-descriptions-item>
          <el-descriptions-item label="测试方法">
            {{ methodLabels[currentCase.test_method] || currentCase.test_method }}
          </el-descriptions-item>
          <el-descriptions-item label="标题" :span="2">{{ currentCase.title }}</el-descriptions-item>
          <el-descriptions-item label="优先级">
            <el-tag :type="getPriorityType(currentCase.priority)">{{ currentCase.priority }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="模块">{{ currentCase.module || '-' }}</el-descriptions-item>
          <el-descriptions-item label="前置条件" :span="2">{{ currentCase.preconditions || '-' }}</el-descriptions-item>
          <el-descriptions-item label="测试步骤" :span="2">
            <ol v-if="currentCase.steps">
              <li v-for="(step, idx) in currentCase.steps" :key="idx">{{ step }}</li>
            </ol>
            <span v-else>-</span>
          </el-descriptions-item>
          <el-descriptions-item label="测试数据" :span="2">
            <pre v-if="currentCase.test_data">{{ JSON.stringify(currentCase.test_data, null, 2) }}</pre>
            <span v-else>-</span>
          </el-descriptions-item>
          <el-descriptions-item label="期望结果" :span="2">{{ currentCase.expected_result || '-' }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import {
  UploadFilled, VideoPlay, RefreshRight
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { deepAnalysisApi } from '@/api/deepAnalysis'
import type {
  WorkflowResponse, DeepAnalysisResult, TestCaseItem
} from '@/api/deepAnalysis'
import MindMapEditor from '@/components/MindMapEditor.vue'

// 状态管理
const workflowState = reactive({
  analysisId: '',
  currentIteration: 0,
  status: '',
  qualityScore: 0,
  analysisResult: null as DeepAnalysisResult | null,
  mindMap: null as any,
  testCases: [] as TestCaseItem[]
})

// 上传
const uploadRef = ref()
const uploading = ref(false)
const requirementText = ref('')
const selectedFile = ref<File | null>(null)

// 测试用例相关
const regenerating = ref(false)
const selectedMethods = ref<string[]>(['equivalence_class', 'boundary_value', 'cause_effect'])
const showMethodSelector = ref(false)
const availableMethods = ref<{ value: string; name: string }[]>([])
const caseDetailVisible = ref(false)
const currentCase = ref<TestCaseItem | null>(null)

// 反馈
const submittingFeedback = ref(false)
const feedbackForm = reactive({
  rating: 3,
  feedback: '',
  specificIssues: [] as string[],
  desiredImprovements: [] as string[]
})

// 计算属性
const needStats = computed(() => {
  const result = workflowState.analysisResult
  if (!result) return []

  const total = [
    result.explicit_needs?.length || 0,
    result.implicit_needs?.length || 0,
    result.boundary_conditions?.length || 0,
    result.exception_scenarios?.length || 0,
    result.non_functional_needs?.length || 0
  ].reduce((a, b) => a + b, 0)

  const stats = [
    { label: '显性需求', count: result.explicit_needs?.length || 0, type: 'primary' },
    { label: '隐性需求', count: result.implicit_needs?.length || 0, type: 'success' },
    { label: '边界条件', count: result.boundary_conditions?.length || 0, type: 'warning' },
    { label: '异常场景', count: result.exception_scenarios?.length || 0, type: 'danger' },
    { label: '非功能性', count: result.non_functional_needs?.length || 0, type: 'info' }
  ]

  return stats.map(s => ({
    ...s,
    percent: total > 0 ? ((s.count / total) * 100).toFixed(1) : '0'
  }))
})

const needTabs = computed(() => {
  const result = workflowState.analysisResult
  if (!result) return []

  return [
    { key: 'explicit', label: '显性需求', count: result.explicit_needs?.length || 0, needs: result.explicit_needs || [], badgeType: 'primary' },
    { key: 'implicit', label: '隐性需求', count: result.implicit_needs?.length || 0, needs: result.implicit_needs || [], badgeType: 'success' },
    { key: 'boundary', label: '边界条件', count: result.boundary_conditions?.length || 0, needs: result.boundary_conditions || [], badgeType: 'warning' },
    { key: 'exception', label: '异常场景', count: result.exception_scenarios?.length || 0, needs: result.exception_scenarios || [], badgeType: 'danger' },
    { key: 'non_functional', label: '非功能性', count: result.non_functional_needs?.length || 0, needs: result.non_functional_needs || [], badgeType: 'info' }
  ]
})

const canSubmitFeedback = computed(() => {
  return workflowState.analysisId &&
    workflowState.testCases.length > 0 &&
    workflowState.currentIteration < 3
})

// 标签映射
const statusLabels: Record<string, string> = {
  pending: '待开始',
  analysis: '分析中',
  mindmap_generated: '思维导图已生成',
  mindmap_confirmed: '思维导图已确认',
  testcases_generated: '测试用例已生成',
  feedback_collected: '反馈已收集',
  completed: '已完成'
}

const methodLabels: Record<string, string> = {
  equivalence_class: '等价类划分',
  boundary_value: '边界值分析',
  cause_effect: '因果图法',
  decision_table: '判定表法',
  scenario: '场景法',
  orthogonal: '正交实验法',
  state_transition: '状态迁移法'
}

// 工具函数
function getPriorityType(priority: string) {
  const map: Record<string, any> = { P0: 'danger', P1: 'warning', P2: 'info', P3: '' }
  return map[priority] || 'info'
}

// 文件处理
function handleFileChange(file: any) {
  selectedFile.value = file.raw
  if (file.raw) {
    uploading.value = true
    deepAnalysisApi.uploadPDF(file.raw)
      .then(handleWorkflowResponse)
      .catch(err => {
        ElMessage.error('上传失败: ' + (err.response?.data?.detail || err.message))
      })
      .finally(() => { uploading.value = false })
  }
}

function handleFileRemove() {
  selectedFile.value = null
}

// 文本分析
function startTextAnalysis() {
  if (!requirementText.value.trim()) return
  uploading.value = true
  deepAnalysisApi.analyzeText(requirementText.value)
    .then(handleWorkflowResponse)
    .catch(err => {
      ElMessage.error('分析失败: ' + (err.response?.data?.detail || err.message))
    })
    .finally(() => { uploading.value = false })
}

// 处理工作流响应
function handleWorkflowResponse(res: WorkflowResponse) {
  if (!res.success) {
    ElMessage.error(res.message)
    return
  }

  workflowState.analysisId = res.analysis_id || ''
  workflowState.currentIteration = res.iteration || 1
  workflowState.status = res.status || ''

  if (res.data) {
    if (res.data.analysis) {
      workflowState.analysisResult = res.data.analysis
    }
    if (res.data.mind_map) {
      workflowState.mindMap = res.data.mind_map
    }
    if (res.data.test_cases) {
      workflowState.testCases = res.data.test_cases
    }
    if (res.data.quality_score) {
      workflowState.qualityScore = res.data.quality_score.overall
    }
  }

  const stepLabels = ['一', '二', '三']
  ElMessage.success(`迭代${stepLabels[(res.iteration || 1) - 1]}完成！${res.message}`)
}

// 思维导图保存
async function handleMindMapSave(editedNodes: any[]) {
  if (!workflowState.analysisId) return

  try {
    const res = await deepAnalysisApi.editMindmap(workflowState.analysisId, editedNodes)
    if (res.success) {
      ElMessage.success('思维导图已保存')
      if (res.data?.mind_map) {
        workflowState.mindMap = res.data.mind_map
      }
    } else {
      ElMessage.error(res.message)
    }
  } catch (err: any) {
    ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message))
  }
}

// 重新生成测试用例
function regenerateCases() {
  showMethodSelector.value = !showMethodSelector.value
  if (!showMethodSelector.value) return

  // 加载可用测试方法
  deepAnalysisApi.getTestMethods().then(res => {
    if (res.success) {
      availableMethods.value = Object.entries(res.methods).map(([key, val]) => ({
        value: key,
        name: val.name
      }))
    }
  })
}

function applyMethodFilter() {
  if (!workflowState.analysisId) return
  regenerating.value = true

  deepAnalysisApi.regenerateTestcases(workflowState.analysisId, selectedMethods.value)
    .then(res => {
      if (res.success && res.data?.test_cases) {
        workflowState.testCases = res.data.test_cases
        ElMessage.success(`已重新生成 ${res.data.test_cases.length} 条测试用例`)
      } else {
        ElMessage.error(res.message)
      }
    })
    .catch(err => {
      ElMessage.error('生成失败: ' + (err.response?.data?.detail || err.message))
    })
    .finally(() => {
      regenerating.value = false
      showMethodSelector.value = false
    })
}

// 测试用例详情
function showCaseDetail(testCase: TestCaseItem) {
  currentCase.value = testCase
  caseDetailVisible.value = true
}

// 提交反馈
function submitFeedback() {
  if (!workflowState.analysisId || !feedbackForm.feedback.trim()) return

  submittingFeedback.value = true
  deepAnalysisApi.submitFeedback(
    workflowState.analysisId,
    feedbackForm.feedback,
    feedbackForm.rating,
    feedbackForm.specificIssues,
    feedbackForm.desiredImprovements
  )
    .then(handleWorkflowResponse)
    .catch(err => {
      ElMessage.error('提交失败: ' + (err.response?.data?.detail || err.message))
    })
    .finally(() => {
      submittingFeedback.value = false
      feedbackForm.feedback = ''
      feedbackForm.specificIssues = []
      feedbackForm.desiredImprovements = []
    })
}

// 完成工作流
function finishWorkflow() {
  ElMessageBox.confirm(
    '三次迭代已完成，确定结束工作流？',
    '确认',
    { type: 'success' }
  ).then(() => {
    workflowState.status = 'completed'
    ElMessage.success('工作流已完成！可导出最终测试用例和思维导图')
  }).catch(() => {})
}

// 加载测试方法
onMounted(() => {
  deepAnalysisApi.getTestMethods().then(res => {
    if (res.success) {
      availableMethods.value = Object.entries(res.methods).map(([key, val]) => ({
        value: key,
        name: val.name
      }))
    }
  })
})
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

.iteration-progress {
  background: #fff;
  padding: 24px;
  border-radius: 8px;
  margin-bottom: 16px;
}

.progress-info {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 16px;
  margin-top: 16px;
}

.quality-score {
  color: #E6A23C;
  font-weight: bold;
  font-size: 16px;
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

.pdf-upload {
  width: 100%;
}

.text-input-area {
  margin-top: 16px;
}

.needs-summary {
  margin-bottom: 16px;
}

.needs-tabs {
  margin-top: 8px;
}

.needs-list {
  max-height: 500px;
  overflow-y: auto;
}

.testcase-list {
  margin-top: 12px;
}

.test-method-selector {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 4px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.method-label {
  font-weight: 600;
  color: #606266;
  white-space: nowrap;
}

:deep(.el-upload-dragger) {
  padding: 40px;
}

:deep(.el-statistic__head) {
  font-size: 13px;
}

:deep(.el-statistic__content) {
  font-size: 24px;
}
</style>