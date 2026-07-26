<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { icons } from '@/icons'
import { testcaseApi } from '@/api/testcase'
import { useUserStore } from '@/stores/user'
import type { Stats, TestCase } from '@/types'

const router = useRouter()
const userStore = useUserStore()
const stats = ref<Stats | null>(null)
const libraryStats = ref<Record<string, any>>({})
const recentCases = ref<TestCase[]>([])
const loading = ref(true)

const userInfo = computed(() => userStore.user)

function getGreeting(): string {
  const hour = new Date().getHours()
  if (hour < 6) return '凌晨好'
  if (hour < 9) return '早上好'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 17) return '下午好'
  if (hour < 19) return '傍晚好'
  if (hour < 22) return '晚上好'
  return '夜深了'
}

async function loadData() {
  loading.value = true
  try {
    const [s, libStats, libList] = await Promise.all([
      testcaseApi.getStats().catch(() => null),
      testcaseApi.getLibraryStats().catch(() => ({})),
      testcaseApi.getLibraryList({ page: 1, page_size: 5 }).catch(() => ({ items: [] }))
    ])
    stats.value = s
    libraryStats.value = libStats as Record<string, any>
    recentCases.value = (libList as any).items || []
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadData()
})

const priorityMap: Record<string, string> = {
  P0: '#ef4444',
  P1: '#f59e0b',
  P2: '#3b82f6',
  P3: '#10b981'
}

const priorityColors: Record<string, string> = {
  P0: 'linear-gradient(135deg, #ef4444, #dc2626)',
  P1: 'linear-gradient(135deg, #f59e0b, #d97706)',
  P2: 'linear-gradient(135deg, #3b82f6, #2563eb)',
  P3: 'linear-gradient(135deg, #10b981, #059669)'
}

const typeColors: string[] = [
  '#6366f1', '#8b5cf6', '#ec4899', '#f43f5e', '#f97316',
  '#eab308', '#22c55e', '#14b8a6', '#06b6d4', '#3b82f6',
  '#6366f1', '#8b5cf6', '#ec4899', '#f43f5e', '#f97316', '#eab308'
]

const passRate = computed(() => {
  if (!stats.value || !stats.value.total_runs) return 0
  return Math.round((stats.value.passed_runs / stats.value.total_runs) * 100)
})

const libTotal = computed(() => libraryStats.value?.total || 0)

const statCards = computed(() => [
  {
    title: '我的测试用例',
    value: libTotal.value,
    icon: icons.ListIcon,
    color: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
    bgColor: 'linear-gradient(135deg, rgba(99,102,241,0.1), rgba(139,92,246,0.1))'
  },
  {
    title: '测试套件',
    value: stats.value?.total_suites || 0,
    icon: icons.FolderOpenIcon,
    color: 'linear-gradient(135deg, #10b981, #059669)',
    bgColor: 'linear-gradient(135deg, rgba(16,185,129,0.1), rgba(5,150,105,0.1))'
  },
  {
    title: '测试运行',
    value: stats.value?.total_runs || 0,
    icon: icons.PlayCircleIcon,
    color: 'linear-gradient(135deg, #3b82f6, #2563eb)',
    bgColor: 'linear-gradient(135deg, rgba(59,130,246,0.1), rgba(37,99,235,0.1))'
  },
  {
    title: '通过率',
    value: passRate.value + '%',
    icon: icons.CheckCircleIcon,
    color: 'linear-gradient(135deg, #22c55e, #16a34a)',
    bgColor: 'linear-gradient(135deg, rgba(34,197,94,0.1), rgba(22,163,74,0.1))'
  }
])

// Test type distribution
const typeDistribution = computed(() => {
  const byType = libraryStats.value?.by_type || {}
  return Object.entries(byType as Record<string, number>)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 8)
})

const maxTypeCount = computed(() => {
  if (typeDistribution.value.length === 0) return 1
  return Math.max(...typeDistribution.value.map(([, c]) => c))
})

// Priority distribution
const priorityDistribution = computed(() => {
  const byPriority = libraryStats.value?.by_priority || {}
  return Object.entries(byPriority as Record<string, number>)
    .sort(([a], [b]) => a.localeCompare(b))
})

const totalPriorityCount = computed(() => {
  return priorityDistribution.value.reduce((sum, [, c]) => sum + c, 0) || 1
})

// Status distribution
const statusDistribution = computed(() => {
  const byStatus = libraryStats.value?.by_status || {}
  return Object.entries(byStatus as Record<string, number>)
})

const statusColorMap: Record<string, string> = {
  '草稿': '#94a3b8',
  'draft': '#94a3b8',
  '已生成': '#3b82f6',
  'generated': '#3b82f6',
  '已评审': '#f59e0b',
  'reviewing': '#f59e0b',
  '已通过': '#10b981',
  'approved': '#10b981',
  '已废弃': '#ef4444',
  'deprecated': '#ef4444',
  'rejected': '#ef4444',
  'updated': '#8b5cf6'
}

const statusLabelMap: Record<string, string> = {
  'draft': '草稿',
  'generated': '已生成',
  'reviewing': '已评审',
  'approved': '已通过',
  'deprecated': '已废弃',
  'rejected': '已拒绝',
  'updated': '已更新'
}

// Module distribution
const moduleDistribution = computed(() => {
  const byModule = libraryStats.value?.by_module || {}
  return Object.entries(byModule as Record<string, number>)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 6)
})

const maxModuleCount = computed(() => {
  if (moduleDistribution.value.length === 0) return 1
  return Math.max(...moduleDistribution.value.map(([, c]) => c))
})

function navigateTo(path: string) {
  router.push(path)
}
</script>

<template>
  <div class="dashboard">
    <div v-if="loading" class="loading-state">
      <div class="loader"></div>
      <p>加载中...</p>
    </div>
    
    <template v-else>
      <div class="dashboard-header">
        <div class="header-left">
          <div class="welcome-section">
            <h1 class="page-title">
              欢迎回来，{{ userInfo?.nickname || userInfo?.username || '用户' }}
            </h1>
            <p class="page-subtitle">
              {{ getGreeting() }} | {{ userInfo?.role === 'admin' ? '管理员' : userInfo?.role === 'tester' ? '测试工程师' : '用户' }}
              <span v-if="userInfo?.department" class="user-department"> | {{ userInfo.department }}</span>
            </p>
          </div>
        </div>
        <div class="header-right">
          <div class="user-info-badge">
            <component :is="icons.UserIcon" class="w-5 h-5" />
            <span class="user-name">{{ userInfo?.username }}</span>
          </div>
          <button class="refresh-btn" @click="loadData()">
            <component :is="icons.RefreshIcon" class="w-4 h-4" />
            刷新数据
          </button>
        </div>
      </div>

      <!-- Stats Cards -->
      <div class="stats-grid">
        <div 
          v-for="(card, index) in statCards" 
          :key="index" 
          class="stat-card"
          :style="{ background: card.bgColor }"
        >
          <div class="stat-icon" :style="{ background: card.color }">
            <component :is="card.icon" class="w-6 h-6" />
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ card.value }}</div>
            <div class="stat-label">{{ card.title }}</div>
          </div>
        </div>
      </div>

      <!-- Main Content Grid -->
      <div class="content-grid">
        <!-- Test Type Distribution -->
        <div class="content-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.ListIcon" class="w-5 h-5" />
              测试类型分布
            </h3>
            <span class="card-badge">{{ libTotal }} 总计</span>
          </div>
          <div class="type-distribution">
            <div v-if="typeDistribution.length === 0" class="empty-small">
              <p>暂无数据</p>
            </div>
            <div 
              v-for="([type, count], i) in typeDistribution" 
              :key="type" 
              class="type-bar-row"
            >
              <span class="type-label" :title="type">{{ type }}</span>
              <div class="type-bar-track">
                <div 
                  class="type-bar-fill" 
                  :style="{ 
                    width: (count / maxTypeCount * 100) + '%',
                    background: typeColors[i % typeColors.length]
                  }"
                ></div>
              </div>
              <span class="type-count">{{ count }}</span>
            </div>
          </div>
        </div>

        <!-- Priority Distribution -->
        <div class="content-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.AlertTriangleIcon" class="w-5 h-5" />
              优先级分布
            </h3>
          </div>
          <div class="priority-distribution">
            <div v-if="priorityDistribution.length === 0" class="empty-small">
              <p>暂无数据</p>
            </div>
            <div 
              v-for="[priority, count] in priorityDistribution" 
              :key="priority" 
              class="priority-item"
            >
              <div class="priority-header">
                <span class="priority-tag" :style="{ background: priorityColors[priority] || '#94a3b8' }">
                  {{ priority }}
                </span>
                <span class="priority-count">{{ count }}</span>
              </div>
              <div class="priority-bar-track">
                <div 
                  class="priority-bar-fill" 
                  :style="{ 
                    width: (count / totalPriorityCount * 100) + '%',
                    background: priorityColors[priority] || 'linear-gradient(135deg, #94a3b8, #64748b)'
                  }"
                ></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Status Distribution -->
        <div class="content-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.CheckCircleIcon" class="w-5 h-5" />
              状态分布
            </h3>
          </div>
          <div class="status-distribution">
            <div v-if="statusDistribution.length === 0" class="empty-small">
              <p>暂无数据</p>
            </div>
            <div class="status-donut-container">
              <svg viewBox="0 0 120 120" class="status-donut">
                <circle cx="60" cy="60" r="50" fill="none" stroke="#f1f5f9" stroke-width="16" />
                <template v-for="([status, count], i) in statusDistribution" :key="status">
                  <circle
                    cx="60" cy="60" r="50"
                    fill="none"
                    :stroke="statusColorMap[status] || '#94a3b8'"
                    stroke-width="16"
                    :stroke-dasharray="(count / libTotal * 314) + ' 314'"
                    :stroke-dashoffset="statusDistribution.slice(0, i).reduce((s, [, c]) => s + (c / libTotal * 314), 0) * -1"
                    transform="rotate(-90 60 60)"
                    stroke-linecap="round"
                  />
                </template>
              </svg>
              <div class="status-center">
                <span class="status-total">{{ libTotal }}</span>
                <span class="status-label">总计</span>
              </div>
            </div>
            <div class="status-legend">
              <div 
                v-for="[status, count] in statusDistribution" 
                :key="status" 
                class="status-legend-item"
              >
                <div class="status-dot" :style="{ background: statusColorMap[status] || '#94a3b8' }"></div>
                <span class="status-name">{{ statusLabelMap[status] || status }}</span>
                <span class="status-num">{{ count }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Module Distribution -->
        <div class="content-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.FolderOpenIcon" class="w-5 h-5" />
              模块分布
            </h3>
          </div>
          <div class="module-distribution">
            <div v-if="moduleDistribution.length === 0" class="empty-small">
              <p>暂无数据</p>
            </div>
            <div 
              v-for="([module, count], i) in moduleDistribution" 
              :key="module" 
              class="module-item"
            >
              <div class="module-rank" :style="{ background: typeColors[i % typeColors.length] }">
                {{ i + 1 }}
              </div>
              <div class="module-info">
                <span class="module-name" :title="module">{{ module }}</span>
                <div class="module-bar-track">
                  <div 
                    class="module-bar-fill" 
                    :style="{ 
                      width: (count / maxModuleCount * 100) + '%',
                      background: typeColors[i % typeColors.length]
                    }"
                  ></div>
                </div>
              </div>
              <span class="module-count">{{ count }}</span>
            </div>
          </div>
        </div>

        <!-- Recent Test Cases -->
        <div class="content-card recent-cases-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.FileTextIcon" class="w-5 h-5" />
              最近创建的测试用例
            </h3>
            <button class="view-all-btn" @click="navigateTo('/testcases/library')">
              查看全部
              <component :is="icons.ArrowRightIcon" class="w-4 h-4" />
            </button>
          </div>
          <div class="cases-list">
            <div 
              v-for="caseItem in recentCases" 
              :key="caseItem.id" 
              class="case-item"
            >
              <div class="case-left">
                <div class="case-status-dot" :style="{ background: statusColorMap[caseItem.status] || '#94a3b8' }"></div>
                <div class="case-info">
                  <h4 class="case-title">{{ caseItem.title }}</h4>
                  <div class="case-meta">
                    <span class="case-type">{{ caseItem.test_type }}</span>
                    <span class="case-priority" :style="{ color: priorityMap[caseItem.priority] }">
                      {{ caseItem.priority }}
                    </span>
                    <span class="case-module">{{ caseItem.module }}</span>
                  </div>
                </div>
              </div>
              <div class="case-right">
                <span class="case-time">{{ caseItem.created_at }}</span>
              </div>
            </div>
            <div v-if="recentCases.length === 0" class="empty-state">
              <component :is="icons.FileTextIcon" class="w-12 h-12 text-gray-400" />
              <p>暂无测试用例，点击下方按钮创建</p>
            </div>
          </div>
        </div>

        <!-- Quick Actions -->
        <div class="content-card quick-actions-card">
          <div class="card-header">
            <h3 class="card-title">
              <component :is="icons.Wand2Icon" class="w-5 h-5" />
              快速操作
            </h3>
          </div>
          <div class="actions-grid">
            <button class="action-btn" @click="navigateTo('/testcases/library')">
              <div class="action-icon" style="background: linear-gradient(135deg, #6366f1, #8b5cf6)">
                <component :is="icons.PlusIcon" class="w-6 h-6" />
              </div>
              <span class="action-text">用例库</span>
            </button>
            <button class="action-btn" @click="navigateTo('/testcases/generate')">
              <div class="action-icon" style="background: linear-gradient(135deg, #f59e0b, #d97706)">
                <component :is="icons.Wand2Icon" class="w-6 h-6" />
              </div>
              <span class="action-text">AI生成</span>
            </button>
            <button class="action-btn" @click="navigateTo('/testcases/import')">
              <div class="action-icon" style="background: linear-gradient(135deg, #10b981, #059669)">
                <component :is="icons.DownloadIcon" class="w-6 h-6" />
              </div>
              <span class="action-text">批量导入</span>
            </button>
            <button class="action-btn" @click="navigateTo('/reports')">
              <div class="action-icon" style="background: linear-gradient(135deg, #3b82f6, #2563eb)">
                <component :is="icons.TrendingUpIcon" class="w-6 h-6" />
              </div>
              <span class="action-text">测试报告</span>
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.dashboard {
  padding: 24px;
  min-height: 100%;
  background: #f8fafc;
}

.dashboard-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 28px;
}

.header-left {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.welcome-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.page-title {
  font-size: 28px;
  font-weight: 700;
  color: #1e293b;
  margin: 0;
}

.page-subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 4px;
}

.user-department {
  color: #6366f1;
  font-weight: 500;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-info-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.1), rgba(139, 92, 246, 0.1));
  border-radius: 12px;
  color: #6366f1;
  font-size: 14px;
  font-weight: 500;
}

.user-name {
  color: #1e293b;
}

.refresh-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  color: #475569;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.refresh-btn:hover {
  background: #f1f5f9;
  border-color: #cbd5e1;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  gap: 16px;
}

.loader {
  width: 48px;
  height: 48px;
  border: 3px solid #e2e8f0;
  border-top-color: #6366f1;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.loading-state p {
  color: #94a3b8;
  font-size: 14px;
}

/* Stats Grid */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 20px;
  margin-bottom: 24px;
}

.stat-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  display: flex;
  align-items: center;
  gap: 16px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  transition: all 0.3s ease;
}

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  flex-shrink: 0;
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #1e293b;
  line-height: 1.2;
}

.stat-label {
  font-size: 13px;
  color: #64748b;
  margin-top: 4px;
}

/* Content Grid */
.content-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.content-card {
  background: white;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 24px;
  border-bottom: 1px solid #f1f5f9;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
  margin: 0;
}

.card-badge {
  font-size: 12px;
  color: #64748b;
  background: #f1f5f9;
  padding: 4px 12px;
  border-radius: 20px;
  font-weight: 500;
}

.view-all-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  background: #f1f5f9;
  border: none;
  border-radius: 8px;
  color: #475569;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.view-all-btn:hover {
  background: #e2e8f0;
}

.empty-small {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: #94a3b8;
  font-size: 14px;
}

/* Type Distribution */
.type-distribution {
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.type-bar-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.type-label {
  width: 80px;
  font-size: 13px;
  color: #475569;
  text-align: right;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex-shrink: 0;
}

.type-bar-track {
  flex: 1;
  height: 8px;
  background: #f1f5f9;
  border-radius: 4px;
  overflow: hidden;
}

.type-bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.6s ease;
  min-width: 4px;
}

.type-count {
  width: 30px;
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  text-align: right;
  flex-shrink: 0;
}

/* Priority Distribution */
.priority-distribution {
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.priority-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.priority-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.priority-tag {
  font-size: 12px;
  font-weight: 600;
  color: white;
  padding: 3px 10px;
  border-radius: 6px;
}

.priority-count {
  font-size: 16px;
  font-weight: 700;
  color: #1e293b;
}

.priority-bar-track {
  height: 6px;
  background: #f1f5f9;
  border-radius: 3px;
  overflow: hidden;
}

.priority-bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.6s ease;
  min-width: 4px;
}

/* Status Distribution */
.status-distribution {
  padding: 20px 24px;
  display: flex;
  align-items: center;
  gap: 24px;
}

.status-donut-container {
  position: relative;
  width: 120px;
  height: 120px;
  flex-shrink: 0;
}

.status-donut {
  width: 100%;
  height: 100%;
}

.status-center {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
}

.status-total {
  display: block;
  font-size: 22px;
  font-weight: 700;
  color: #1e293b;
}

.status-label {
  display: block;
  font-size: 11px;
  color: #94a3b8;
}

.status-legend {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}

.status-legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-name {
  font-size: 13px;
  color: #475569;
  flex: 1;
}

.status-num {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
}

/* Module Distribution */
.module-distribution {
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.module-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.module-rank {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.module-info {
  flex: 1;
  min-width: 0;
}

.module-name {
  font-size: 13px;
  color: #475569;
  display: block;
  margin-bottom: 6px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.module-bar-track {
  height: 6px;
  background: #f1f5f9;
  border-radius: 3px;
  overflow: hidden;
}

.module-bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.6s ease;
  min-width: 4px;
}

.module-count {
  font-size: 16px;
  font-weight: 700;
  color: #1e293b;
  flex-shrink: 0;
  width: 30px;
  text-align: right;
}

/* Recent Cases */
.cases-list {
  padding: 16px;
}

.case-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: #f8fafc;
  border-radius: 12px;
  margin-bottom: 12px;
  transition: all 0.2s ease;
}

.case-item:hover {
  background: #f1f5f9;
}

.case-item:last-child {
  margin-bottom: 0;
}

.case-left {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.case-status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.case-info {
  flex: 1;
  min-width: 0;
}

.case-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
  margin: 0 0 6px 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.case-meta {
  display: flex;
  gap: 10px;
}

.case-type {
  font-size: 12px;
  color: #64748b;
}

.case-priority {
  font-size: 12px;
  font-weight: 500;
}

.case-module {
  font-size: 12px;
  color: #94a3b8;
}

.case-right {
  margin-left: 16px;
}

.case-time {
  font-size: 12px;
  color: #94a3b8;
  white-space: nowrap;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px;
  gap: 12px;
}

.empty-state p {
  color: #94a3b8;
  font-size: 14px;
  margin: 0;
}

/* Quick Actions */
.actions-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  padding: 20px;
}

.action-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px;
  background: #f8fafc;
  border: none;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.action-btn:hover {
  background: #f1f5f9;
  transform: translateY(-2px);
}

.action-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
}

.action-text {
  font-size: 13px;
  font-weight: 500;
  color: #475569;
}

/* Responsive */
@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .dashboard {
    padding: 16px;
  }
  .dashboard-header {
    flex-direction: column;
    gap: 16px;
  }
  .stats-grid {
    grid-template-columns: 1fr 1fr;
  }
  .status-distribution {
    flex-direction: column;
    align-items: center;
  }
}
</style>