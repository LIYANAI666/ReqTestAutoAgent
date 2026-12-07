<script setup lang="ts">
/**
 * 首页工作台
 * 所有数字均来自真实接口：项目列表、用例库统计、后端健康检查、当前账号的模型配置。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  DocumentAdd,
  FolderOpened,
  Grid,
  MagicStick,
  MagicStick as SparkIcon,
  Share,
  Tickets,
  Upload,
  WarningFilled
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import { projectApi, type ProjectInfo } from '@/api/project'
import { testcaseApi } from '@/api/testcase'
import { getHealth, type HealthResponse } from '@/api/system'
import { llmApi, type ProviderConfig } from '@/api/llm'
import { formatDateTime } from '@/utils/format'
import { useUserStore } from '@/stores/user'
import { t } from '@/i18n'

const router = useRouter()
const userStore = useUserStore()

const loading = ref(true)
const projectsError = ref('')
const projects = ref<ProjectInfo[]>([])
const caseTotal = ref(0)
const health = ref<HealthResponse | null>(null)
const healthError = ref('')
const modelConfigs = ref<ProviderConfig[]>([])

const greeting = computed(() => {
  const hour = new Date().getHours()
  const name = userStore.user?.nickname || userStore.user?.username || ''
  let prefix = t('dashboard.greetingMorning')
  if (hour < 6) prefix = t('dashboard.greetingNight')
  else if (hour < 12) prefix = t('dashboard.greetingMorning')
  else if (hour < 18) prefix = t('dashboard.greetingAfternoon')
  else prefix = t('dashboard.greetingEvening')
  return name ? `${prefix}，${name}` : prefix
})

const quickEntries = [
  { key: 'analysis', path: '/analysis', labelKey: 'dashboard.quick.analysis', descKey: 'dashboard.quick.analysisDesc', icon: MagicStick },
  { key: 'mindmap', path: '/mindmap', labelKey: 'dashboard.quick.mindmap', descKey: 'dashboard.quick.mindmapDesc', icon: Share },
  { key: 'cases', path: '/testcases', labelKey: 'dashboard.quick.cases', descKey: 'dashboard.quick.casesDesc', icon: Tickets },
  { key: 'projects', path: '/projects', labelKey: 'dashboard.quick.projects', descKey: 'dashboard.quick.projectsDesc', icon: FolderOpened }
]

const flowSteps = [
  { key: 'upload', path: '/projects/new', labelKey: 'dashboard.flow.upload', descKey: 'dashboard.flow.uploadDesc', icon: Upload },
  { key: 'analyze', path: '/analysis', labelKey: 'dashboard.flow.analyze', descKey: 'dashboard.flow.analyzeDesc', icon: SparkIcon },
  { key: 'mindmap', path: '/mindmap', labelKey: 'dashboard.flow.mindmap', descKey: 'dashboard.flow.mindmapDesc', icon: Share },
  { key: 'structure', path: '/mindmap', labelKey: 'dashboard.flow.structure', descKey: 'dashboard.flow.structureDesc', icon: Grid },
  { key: 'cases', path: '/testcases', labelKey: 'dashboard.flow.cases', descKey: 'dashboard.flow.casesDesc', icon: Tickets }
]

const recentProjects = computed(() => projects.value.slice(0, 5))
/** 只有真实连通性测试通过的配置才算「已验证」；填了 Key 不等于能用 */
const verifiedModels = computed(() =>
  modelConfigs.value.filter((item) => item.config_state === 'verified' && item.is_enabled)
)
const unverifiedModels = computed(() =>
  modelConfigs.value.filter((item) => item.config_state !== 'verified')
)
const defaultModel = computed(() => modelConfigs.value.find((item) => item.is_default) || null)

const llmState = computed(() => {
  const raw = health.value?.llm || ''
  if (healthError.value) return { tone: 'danger', label: t('health.unhealthy'), detail: healthError.value }
  // 用户自己的配置优先：全局 .env 没配不代表用户没配，反之亦然
  if (!loading.value && verifiedModels.value.length > 0) {
    return { tone: 'success', label: t('health.ready'), detail: '' }
  }
  if (!loading.value && modelConfigs.value.length > 0) {
    return {
      tone: 'warning',
      label: t('health.not_configured'),
      detail: t('dashboard.modelUnverifiedHint', { count: unverifiedModels.value.length })
    }
  }
  if (!raw) return { tone: 'neutral', label: '-', detail: '' }
  if (raw === 'healthy') return { tone: 'success', label: t('health.healthy'), detail: '' }
  if (raw === 'not_configured') return { tone: 'warning', label: t('health.not_configured'), detail: '' }
  if (raw === 'disabled') return { tone: 'neutral', label: t('health.degraded'), detail: '' }
  return { tone: 'danger', label: t('health.unhealthy'), detail: raw }
})

async function loadData() {
  loading.value = true
  projectsError.value = ''
  healthError.value = ''

  const [projectResult, statsResult, healthResult, modelResult] = await Promise.allSettled([
    projectApi.getList(),
    testcaseApi.getLibraryStats(),
    getHealth(),
    llmApi.list()
  ])

  if (projectResult.status === 'fulfilled') {
    projects.value = projectResult.value.items || []
  } else {
    projects.value = []
    projectsError.value = t('dashboard.projectsError')
  }

  if (statsResult.status === 'fulfilled') {
    const total = Number((statsResult.value as Record<string, unknown>)?.total ?? 0)
    caseTotal.value = Number.isFinite(total) ? total : 0
  } else {
    caseTotal.value = 0
  }

  if (healthResult.status === 'fulfilled') {
    health.value = healthResult.value
  } else {
    health.value = null
    healthError.value = t('dashboard.healthError')
  }

  if (modelResult.status === 'fulfilled') {
    modelConfigs.value = modelResult.value.data.items
  } else {
    modelConfigs.value = []
  }

  loading.value = false
}

onMounted(loadData)
</script>

<template>
  <div class="rt-page dashboard">
    <!-- 欢迎区 -->
    <section class="hero">
      <div class="hero__text">
        <p class="hero__greeting">{{ greeting }}</p>
        <h1 class="hero__title">{{ t('dashboard.heroTitle') }}</h1>
        <p class="hero__desc">{{ t('dashboard.heroDesc') }}</p>
        <div class="hero__actions">
          <el-button type="primary" size="large" @click="router.push('/projects/new')">
            <el-icon class="mr-6"><DocumentAdd /></el-icon>
            {{ t('dashboard.createProject') }}
          </el-button>
          <el-button size="large" @click="router.push('/demo')">
            <el-icon class="mr-6"><SparkIcon /></el-icon>
            {{ t('dashboard.demoEntry') }}
          </el-button>
        </div>
      </div>
      <div class="hero__stats">
        <div class="hero-stat">
          <span class="hero-stat__label">{{ t('dashboard.statProjects') }}</span>
          <span class="hero-stat__value">{{ loading ? '—' : projects.length }}</span>
        </div>
        <div class="hero-stat">
          <span class="hero-stat__label">{{ t('dashboard.statCases') }}</span>
          <span class="hero-stat__value">{{ loading ? '—' : caseTotal }}</span>
        </div>
      </div>
    </section>

    <!-- 快捷入口 -->
    <section class="quick-grid">
      <button
        v-for="entry in quickEntries"
        :key="entry.key"
        type="button"
        class="quick-card"
        @click="router.push(entry.path)"
      >
        <span class="quick-card__icon">
          <el-icon><component :is="entry.icon" /></el-icon>
        </span>
        <span class="quick-card__text">
          <span class="quick-card__title">{{ t(entry.labelKey) }}</span>
          <span class="quick-card__desc">{{ t(entry.descKey) }}</span>
        </span>
        <el-icon class="quick-card__arrow"><ArrowRight /></el-icon>
      </button>
    </section>

    <!-- 流程 + 模型状态 -->
    <section class="split">
      <AppCard :title="t('dashboard.flowTitle')">
        <template #icon>
          <span class="card-icon"><el-icon><SparkIcon /></el-icon></span>
        </template>
        <ol class="flow">
          <li v-for="(step, index) in flowSteps" :key="step.key" class="flow__step">
            <button type="button" class="flow__btn" @click="router.push(step.path)">
              <span class="flow__index">{{ index + 1 }}</span>
              <span class="flow__icon"><el-icon><component :is="step.icon" /></el-icon></span>
              <span class="flow__label">{{ t(step.labelKey) }}</span>
              <span class="flow__desc">{{ t(step.descKey) }}</span>
            </button>
            <el-icon v-if="index < flowSteps.length - 1" class="flow__arrow"><ArrowRight /></el-icon>
          </li>
        </ol>
      </AppCard>

      <AppCard :title="t('dashboard.modelTitle')">
        <template #icon>
          <span class="card-icon"><el-icon><MagicStick /></el-icon></span>
        </template>
        <template #extra>
          <el-button link type="primary" @click="router.push('/models')">
            {{ t('dashboard.modelManage') }}
          </el-button>
        </template>

        <div class="health-row">
          <span class="health-row__name">{{ t('dashboard.modelService') }}</span>
          <span v-if="loading" class="health-row__value">—</span>
          <span v-else class="health-pill" :class="`health-pill--${llmState.tone}`">
            {{ llmState.label }}
          </span>
        </div>
        <p v-if="llmState.detail" class="health-detail">
          <el-icon><WarningFilled /></el-icon>
          {{ llmState.detail }}
        </p>

        <div class="model-summary">
          <div class="model-summary__item">
            <span class="model-summary__value">{{ loading ? '—' : verifiedModels.length }}</span>
            <span class="model-summary__label">{{ t('dashboard.modelVerified') }}</span>
          </div>
          <div class="model-summary__item">
            <span class="model-summary__value">{{ loading ? '—' : unverifiedModels.length }}</span>
            <span class="model-summary__label">{{ t('dashboard.modelUnverified') }}</span>
          </div>
          <div class="model-summary__item">
            <span class="model-summary__value model-summary__value--text">
              {{ loading ? '—' : defaultModel?.name || t('dashboard.modelNone') }}
            </span>
            <span class="model-summary__label">{{ t('dashboard.modelDefault') }}</span>
          </div>
        </div>
        <p class="health-hint">{{ t('dashboard.modelHint') }}</p>

        <div class="demo-strip">
          <div>
            <p class="demo-strip__title">{{ t('dashboard.demoTitle') }}</p>
            <p class="demo-strip__desc">{{ t('dashboard.demoHint') }}</p>
          </div>
          <el-button size="small" plain type="primary" @click="router.push('/demo')">
            {{ t('nav.demoAction') }}
          </el-button>
        </div>
      </AppCard>
    </section>

    <!-- 最近项目 -->
    <AppCard :title="t('dashboard.recentTitle')" flush class="recent-card">
      <template #icon>
        <span class="card-icon"><el-icon><FolderOpened /></el-icon></span>
      </template>
      <template #extra>
        <el-button link type="primary" @click="router.push('/projects')">
          {{ t('dashboard.viewAll') }}
        </el-button>
      </template>

      <LoadingState v-if="loading" variant="skeleton" :rows="4" />
      <ErrorState v-else-if="projectsError" :message="projectsError" show-retry @retry="loadData" />
      <EmptyState
        v-else-if="recentProjects.length === 0"
        :title="t('dashboard.recentEmpty')"
        :action-text="t('dashboard.createProject')"
        @action="router.push('/projects/new')"
      />
      <ul v-else class="project-list">
        <li v-for="project in recentProjects" :key="project.project_id" class="project-row">
          <span class="project-row__icon"><el-icon><FolderOpened /></el-icon></span>
          <div class="project-row__info">
            <p class="project-row__name">{{ project.name }}</p>
            <p class="project-row__meta">
              <span>{{ t('common.createdAt') }} {{ formatDateTime(project.created_at) }}</span>
              <span>{{ t('common.updatedAt') }} {{ formatDateTime(project.updated_at) }}</span>
            </p>
          </div>
          <StatusTag :value="project.status" kind="project" dot />
          <el-button link type="primary" @click="router.push('/analysis')">
            {{ t('dashboard.continueWork') }}
          </el-button>
        </li>
      </ul>
    </AppCard>
  </div>
</template>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* 欢迎区 —— 仪器面板，不是彩色横幅。
   深色渐变 + 两处径向光晕 + 顶部一道发丝光缝；数字用等宽字体。
   大面积亮蓝渐变在深空画布上会像一块贴上去的海报，破坏"一整块表面"的连续感。 */
.hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  padding: 30px 32px;
  border-radius: var(--rt-radius-lg);
  border: 1px solid rgba(120, 170, 255, 0.2);
  background-color: #080d18;
  background-image:
    radial-gradient(120% 130% at 0% 0%, rgba(59, 130, 246, 0.22), transparent 56%),
    radial-gradient(100% 120% at 100% 0%, rgba(34, 211, 238, 0.12), transparent 58%),
    linear-gradient(180deg, #0a1220 0%, #05080f 100%);
  box-shadow: 0 48px 90px -56px rgba(0, 0, 0, 1), inset 0 1px 0 rgba(255, 255, 255, 0.09);
  color: var(--rt-text);
  overflow: hidden;
  position: relative;
  isolation: isolate;
}

/* 顶部流光：全页唯一常驻动画，所以压在 0.85 透明度、7s 周期 */
.hero::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  z-index: 2;
  pointer-events: none;
  opacity: 0.85;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(96, 165, 250, 0.9),
    rgba(34, 211, 238, 0.75),
    transparent
  );
  background-size: 45% 100%;
  background-repeat: no-repeat;
  animation: rt-flow 7s linear infinite;
}

.hero::after {
  content: '';
  position: absolute;
  right: -60px;
  top: -80px;
  width: 260px;
  height: 260px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(96, 165, 250, 0.16) 0%, transparent 70%);
  pointer-events: none;
  z-index: 0;
}

.hero__text {
  max-width: 640px;
  position: relative;
  z-index: 1;
}

.hero__greeting {
  margin: 0 0 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #8fb6e8;
}

.hero__title {
  margin: 0 0 10px;
  font-size: 26px;
  line-height: 1.35;
  font-weight: 600;
  color: var(--rt-text);
  letter-spacing: -0.2px;
  text-shadow: 0 0 24px rgba(96, 165, 250, 0.18);
}

.hero__desc {
  margin: 0 0 20px;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--rt-text-2);
}

.hero__actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.hero__actions :deep(.el-button) {
  border: 0;
}

.hero__stats {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
  position: relative;
  z-index: 1;
}

/* 读数井：半透明玻璃 + 发丝边，数字等宽，六张卡数位才会竖向对齐 */
.hero-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 108px;
  padding: 14px 18px;
  border-radius: var(--rt-radius-md);
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(120, 170, 255, 0.16);
  -webkit-backdrop-filter: blur(8px);
  backdrop-filter: blur(8px);
}

.hero-stat__label {
  font-size: 10.5px;
  font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--rt-text-3);
}

.hero-stat__value {
  font-family: var(--rt-font-mono);
  font-size: 26px;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  background: var(--rt-gradient-numeral);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 0 18px rgba(96, 165, 250, 0.35));
}

/* 快捷入口 */
.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.quick-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  background: rgba(15, 24, 39, 0.7);
  border: 1px solid var(--rt-border);
  -webkit-backdrop-filter: blur(18px) saturate(150%);
  backdrop-filter: blur(18px) saturate(150%);
  box-shadow: var(--rt-shadow-md), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.quick-card:hover {
  border-color: var(--rt-border-strong);
  box-shadow: var(--rt-shadow-lg), inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.quick-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 18px;
  flex-shrink: 0;
}

.quick-card__text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.quick-card__title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--rt-text);
}

.quick-card__desc {
  font-size: 12px;
  line-height: 1.5;
  color: var(--rt-text-3);
}

.quick-card__arrow {
  margin-left: auto;
  color: var(--rt-text-3);
  font-size: 13px;
}

/* 两栏 */
.split {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
  gap: 14px;
}

.card-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 15px;
}

/* 流程 */
.flow {
  display: flex;
  align-items: stretch;
  gap: 4px;
  list-style: none;
  margin: 0;
  padding: 0;
}

.flow__step {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 1;
  min-width: 0;
}

.flow__btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  padding: 14px 8px;
  border: 1px dashed transparent;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
  font-family: inherit;
  cursor: pointer;
  transition: background 0.18s ease, border-color 0.18s ease;
}

.flow__btn:hover {
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
}

.flow__index {
  font-size: 11px;
  font-weight: 600;
  color: var(--rt-primary);
}

.flow__icon {
  font-size: 20px;
  color: var(--rt-primary);
}

.flow__label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--rt-text);
}

.flow__desc {
  font-size: 11px;
  line-height: 1.4;
  color: var(--rt-text-3);
  text-align: center;
}

.flow__arrow {
  color: var(--rt-border);
  font-size: 13px;
  flex-shrink: 0;
}

/* 健康状态 */
.health-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.health-row__name {
  font-size: 13px;
  color: var(--rt-text-2);
}

.health-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: var(--rt-radius-pill);
  font-size: 12px;
  font-weight: 500;
}

.health-pill--success {
  color: var(--rt-success);
  background: var(--rt-success-soft);
}

.health-pill--warning {
  color: var(--rt-warning-text);
  background: var(--rt-warning-soft);
}

.health-pill--danger {
  color: var(--rt-danger);
  background: var(--rt-danger-soft);
}

.health-pill--neutral {
  color: var(--rt-text-2);
  background: var(--rt-border-soft);
}

.health-detail {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-danger);
  word-break: break-all;
}

.health-hint {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

/* 模型配置概览 */
.model-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.model-summary__item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface);
}

.model-summary__value {
  font-size: 18px;
  font-weight: 600;
  line-height: 1.3;
  color: var(--rt-text);
}

.model-summary__value--text {
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.model-summary__label {
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.demo-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--rt-primary-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-primary-soft);
}

.demo-strip__title {
  margin: 0 0 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--rt-primary-dark);
}

.demo-strip__desc {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--rt-text-2);
}

/* 最近项目 */
.project-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.project-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 20px;
  border-bottom: 1px solid var(--rt-border-soft);
  transition: background 0.18s ease;
}

.project-row:last-child {
  border-bottom: 0;
}

.project-row:hover {
  background: var(--rt-surface-muted);
}

.project-row__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  flex-shrink: 0;
}

.project-row__info {
  min-width: 0;
  flex: 1;
}

.project-row__name {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--rt-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.project-row__meta {
  display: flex;
  gap: 16px;
  margin: 4px 0 0;
  font-size: 11.5px;
  color: var(--rt-text-3);
  flex-wrap: wrap;
}

.mr-6 {
  margin-right: 6px;
}

@media (max-width: 1280px) {
  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .split {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 900px) {
  .hero {
    flex-direction: column;
    align-items: flex-start;
    padding: 24px;
  }

  .hero__stats {
    width: 100%;
  }

  .hero-stat {
    flex: 1;
  }

  .quick-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .flow {
    flex-wrap: wrap;
  }

  .flow__step {
    flex: 1 1 45%;
  }

  .flow__arrow {
    display: none;
  }

  .project-row__meta {
    flex-direction: column;
    gap: 2px;
  }
}
</style>
