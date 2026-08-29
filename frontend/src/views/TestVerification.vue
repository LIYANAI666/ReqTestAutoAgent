<template>
  <div class="verification-page">
    <div class="page-header">
      <h2>测试验证面板</h2>
      <p class="page-desc">执行3轮系统功能纠察，验证登录流程、数据存储、缓存更新和信息回显的完整性。</p>
    </div>

    <!-- 操作区 -->
    <div class="action-bar">
      <el-button type="primary" :loading="runningAll" @click="runAllRounds">
        <el-icon><VideoPlay /></el-icon> 执行全部3轮测试
      </el-button>
      <el-button :loading="runningRound === 1" @click="runRound(1)">第1轮：基础验证</el-button>
      <el-button :loading="runningRound === 2" @click="runRound(2)">第2轮：草稿机制</el-button>
      <el-button :loading="runningRound === 3" @click="runRound(3)">第3轮：稳定性验证</el-button>
      <el-button type="success" :loading="generatingReport" @click="generateReport">
        <el-icon><Document /></el-icon> 生成测试报告
      </el-button>
      <el-button type="warning" :loading="creatingAccounts" @click="createAccounts">
        <el-icon><UserFilled /></el-icon> 创建测试账号
      </el-button>
    </div>

    <!-- 统计概览 -->
    <div class="stats-row" v-if="summary">
      <el-card shadow="hover" class="stat-card">
        <div class="stat-value" :class="summary.pass_rate === '100.0%' ? 'text-success' : 'text-warning'">
          {{ summary.pass_rate }}
        </div>
        <div class="stat-label">通过率</div>
      </el-card>
      <el-card shadow="hover" class="stat-card">
        <div class="stat-value">{{ summary.total }}</div>
        <div class="stat-label">总测试数</div>
      </el-card>
      <el-card shadow="hover" class="stat-card stat-passed">
        <div class="stat-value text-success">{{ summary.passed }}</div>
        <div class="stat-label">通过</div>
      </el-card>
      <el-card shadow="hover" class="stat-card stat-failed">
        <div class="stat-value text-danger">{{ summary.failed }}</div>
        <div class="stat-label">失败</div>
      </el-card>
      <el-card shadow="hover" class="stat-card stat-blocked">
        <div class="stat-value text-warning">{{ summary.blocked }}</div>
        <div class="stat-label">阻塞</div>
      </el-card>
    </div>

    <!-- 各轮次结果 -->
    <div class="rounds-section" v-if="roundsData">
      <el-card
        v-for="(rd, key) in roundsData"
        :key="key"
        shadow="hover"
        class="round-card"
      >
        <template #header>
          <div class="round-header">
            <span>{{ String(key).replace('round_', '第') }}轮</span>
            <el-tag
              :type="rd.failed === 0 ? 'success' : 'danger'"
            >
              {{ rd.failed === 0 ? '全部通过' : `${rd.failed}项失败` }}
            </el-tag>
          </div>
        </template>
        <div class="round-stats">
          <span>总: {{ rd.total }}</span>
          <span class="text-success">通过: {{ rd.passed }}</span>
          <span class="text-danger" v-if="rd.failed > 0">失败: {{ rd.failed }}</span>
          <span class="text-warning" v-if="rd.blocked > 0">阻塞: {{ rd.blocked }}</span>
        </div>
      </el-card>
    </div>

    <!-- 详细结果表格 -->
    <el-card shadow="never" v-if="results.length > 0">
      <template #header>
        <span>详细测试结果</span>
      </template>
      <el-table :data="results" stripe border style="width: 100%" max-height="600">
        <el-table-column prop="record_id" label="编号" width="90" />
        <el-table-column prop="round" label="轮次" width="60" />
        <el-table-column prop="test_category" label="类别" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ categoryLabels[row.test_category] || row.test_category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="test_name" label="测试名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="expected_result" label="期望结果" min-width="200" show-overflow-tooltip />
        <el-table-column prop="actual_result" label="实际结果" min-width="200" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">
              {{ statusLabels[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="issues_found" label="问题" min-width="150" show-overflow-tooltip />
        <el-table-column prop="fix_description" label="修复方案" min-width="150" show-overflow-tooltip />
      </el-table>
    </el-card>

    <!-- 测试账号信息 -->
    <el-card shadow="never" v-if="testAccounts.length > 0" class="accounts-card">
      <template #header>
        <span>测试账号信息</span>
      </template>
      <el-table :data="testAccounts" stripe border>
        <el-table-column prop="username" label="用户名" width="150" />
        <el-table-column prop="password" label="密码" width="150" />
        <el-table-column prop="email" label="邮箱" width="200" />
        <el-table-column prop="phone" label="手机号" width="130" />
        <el-table-column prop="nickname" label="昵称" width="120" />
        <el-table-column prop="real_name" label="真实姓名" width="100" />
        <el-table-column prop="department" label="部门" width="120" />
        <el-table-column prop="role" label="角色" width="80" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'created' ? 'success' : row.status === 'already_exists' ? 'info' : 'danger'" size="small">
              {{ row.status === 'created' ? '已创建' : row.status === 'already_exists' ? '已存在' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 测试报告 -->
    <el-card shadow="never" v-if="reportContent" class="report-card">
      <template #header>
        <div class="report-header">
          <span>测试报告</span>
          <el-button size="small" @click="copyReport">复制报告</el-button>
        </div>
      </template>
      <div class="markdown-body" v-html="renderedReport"></div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { VideoPlay, Document, UserFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { get, post } from '@/utils/http'

interface VerificationResult {
  record_id: string
  round: number
  test_category: string
  test_name: string
  expected_result: string
  actual_result: string
  status: string
  issues_found: string
  fix_description: string
  executed_at: string
}

const runningAll = ref(false)
const runningRound = ref(0)
const generatingReport = ref(false)
const creatingAccounts = ref(false)
const results = ref<VerificationResult[]>([])
const summary = ref<any>(null)
const roundsData = ref<any>(null)
const reportContent = ref('')
const testAccounts = ref<any[]>([])

const categoryLabels: Record<string, string> = {
  cache: '缓存',
  database: '数据库',
  recall: '回显',
  constraint: '字段约束',
  login: '登录'
}

const statusLabels: Record<string, string> = {
  pass: '通过',
  fail: '失败',
  blocked: '阻塞',
  pending: '待执行'
}

const statusType = (status: string) => {
  const map: Record<string, string> = { pass: 'success', fail: 'danger', blocked: 'warning', pending: 'info' }
  return map[status] || 'info'
}

async function fetchResults() {
  try {
    const res: any = await get('/verification/results')
    if (res.success && res.data) {
      results.value = res.data.results || []
      summary.value = res.data.summary || null
      roundsData.value = res.data.rounds || null
    }
  } catch {
    // 静默
  }
}

async function runRound(round: number) {
  runningRound.value = round
  try {
    const res: any = await post(`/verification/run/${round}`)
    if (res.success) {
      ElMessage.success(`第${round}轮测试完成: ${res.data.passed}通过, ${res.data.failed}失败`)
      await fetchResults()
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '测试执行失败')
  } finally {
    runningRound.value = 0
  }
}

async function runAllRounds() {
  runningAll.value = true
  try {
    const res: any = await post('/verification/run/all')
    if (res.success) {
      ElMessage.success(`全部3轮测试完成: 通过率 ${res.data.pass_rate}`)
      await fetchResults()
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '测试执行失败')
  } finally {
    runningAll.value = false
  }
}

async function generateReport() {
  generatingReport.value = true
  try {
    const res: any = await get('/verification/report')
    if (res.success && res.data) {
      reportContent.value = res.data.report
      ElMessage.success('测试报告已生成')
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '报告生成失败')
  } finally {
    generatingReport.value = false
  }
}

async function createAccounts() {
  creatingAccounts.value = true
  try {
    const res: any = await post('/verification/accounts')
    if (res.success && res.data) {
      testAccounts.value = res.data.accounts || []
      ElMessage.success(res.message)
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '账号创建失败')
  } finally {
    creatingAccounts.value = false
  }
}

function copyReport() {
  if (reportContent.value) {
    navigator.clipboard.writeText(reportContent.value).then(() => {
      ElMessage.success('报告已复制到剪贴板')
    })
  }
}

// 简单的Markdown渲染
const renderedReport = computed(() => {
  if (!reportContent.value) return ''
  return reportContent.value
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/^---$/gm, '<hr>')
    .replace(/^\|(.+)\|$/gm, (match: string) => {
      const cells = match.split('|').filter(c => c.trim())
      if (cells.every((c: string) => c.trim().match(/^[-:]+$/))) {
        return ''
      }
      const row = cells.map((c: string) => `<td>${c.trim()}</td>`).join('')
      return `<tr>${row}</tr>`
    })
})

// 初始加载
fetchResults()
</script>

<style scoped>
.verification-page {
  padding: 24px;
  max-width: 1400px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  font-size: 20px;
  color: #303133;
}

.page-desc {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.action-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.stats-row {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  flex: 1;
  text-align: center;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.text-success { color: #67C23A; }
.text-danger { color: #F56C6C; }
.text-warning { color: #E6A23C; }

.rounds-section {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
}

.round-card {
  flex: 1;
}

.round-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.round-stats {
  display: flex;
  gap: 16px;
  font-size: 14px;
}

.report-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.markdown-body {
  line-height: 1.8;
  font-size: 14px;
}

.markdown-body :deep(h1) {
  font-size: 22px;
  border-bottom: 2px solid #eee;
  padding-bottom: 8px;
}

.markdown-body :deep(h2) {
  font-size: 18px;
  margin-top: 20px;
}

.markdown-body :deep(h3) {
  font-size: 16px;
  margin-top: 16px;
}

.markdown-body :deep(hr) {
  border: none;
  border-top: 1px solid #eee;
  margin: 16px 0;
}

.markdown-body :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
}

.markdown-body :deep(td) {
  border: 1px solid #ddd;
  padding: 6px 10px;
  font-size: 13px;
}

.report-card,
.accounts-card {
  margin-top: 20px;
}
</style>