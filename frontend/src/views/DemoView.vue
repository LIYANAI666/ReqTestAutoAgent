<script setup lang="ts">
/**
 * 演示模式
 *
 * 目的：在没有任何模型配置的情况下，让用户看到「需求解析 → 测试点脑图 → 测试用例」
 * 三段真实产物长什么样。数据来自后端预置数据集，纯只读：
 * 不调模型、不写数据库、不消耗额度，因此可以放心给访客使用。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { VideoPlay } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import MindMapEditor from '@/components/mind-map/MindMapEditor.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { fetchDemoDataset, type DemoDataset } from '@/api/demo'
import { t } from '@/i18n'

type StageKey = 'analysis' | 'mindmap' | 'cases'

const router = useRouter()

const loading = ref(true)
const loadError = ref('')
const data = ref<DemoDataset | null>(null)
const stage = ref<StageKey>('analysis')
const priority = ref('')

const stages: Array<{ key: StageKey; labelKey: string; descKey: string }> = [
  { key: 'analysis', labelKey: 'demo.stage.analysis', descKey: 'demo.stage.analysisDesc' },
  { key: 'mindmap', labelKey: 'demo.stage.mindmap', descKey: 'demo.stage.mindmapDesc' },
  { key: 'cases', labelKey: 'demo.stage.cases', descKey: 'demo.stage.casesDesc' }
]

const counts = computed(() => data.value?.analysis.counts ?? null)
const cases = computed(() => data.value?.cases ?? [])
const priorityOptions = computed(() =>
  ['P0', 'P1', 'P2', 'P3'].filter((item) => (data.value?.case_stats?.[item] ?? 0) > 0)
)
const filteredCases = computed(() =>
  priority.value ? cases.value.filter((item) => item.priority === priority.value) : cases.value
)

const metrics = computed(() => {
  const value = counts.value
  if (!value) return []
  return [
    { key: 'main', labelKey: 'demo.count.main', value: value.main_functions },
    { key: 'sub', labelKey: 'demo.count.sub', value: value.sub_functions },
    { key: 'point', labelKey: 'demo.count.point', value: value.test_points },
    { key: 'rule', labelKey: 'demo.count.rule', value: value.rule_clauses },
    { key: 'case', labelKey: 'demo.count.case', value: value.cases }
  ]
})

function riskLabel(level: string) {
  if (level === 'high') return t('demo.risk.high')
  if (level === 'medium') return t('demo.risk.medium')
  return t('demo.risk.low')
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    data.value = await fetchDemoDataset()
  } catch {
    data.value = null
    loadError.value = t('demo.loadFailed')
    ElMessage.error(loadError.value)
  } finally {
    loading.value = false
  }
}

/**
 * 把演示需求带进真实工作流。
 * 需求正文较长，走 sessionStorage 而不是 query，避免超长 URL。
 */
function runWithRequirement() {
  const text = data.value?.requirement.text
  if (!text) return
  try {
    sessionStorage.setItem('rt_demo_requirement', text)
  } catch {
    /* 隐私模式禁用 storage 时降级为空白工作流 */
  }
  router.push('/mindmap-review?from=demo')
}

onMounted(load)
</script>

<template>
  <div class="rt-page demo-page">
    <PageHeader :title="t('demo.title')" :description="t('demo.subtitle')">
      <template #actions>
        <el-tag effect="plain" class="demo-badge">{{ t('demo.badge') }}</el-tag>
        <el-button :disabled="!data" @click="runWithRequirement">
          <el-icon class="mr-6"><VideoPlay /></el-icon>
          {{ t('demo.tryIt') }}
        </el-button>
      </template>
    </PageHeader>

    <LoadingState v-if="loading" variant="skeleton" :rows="6" />
    <ErrorState v-else-if="loadError" :message="loadError" show-retry @retry="load" />

    <template v-else-if="data">
      <!-- 阶段轨：01 / 02 / 03，与登录页的序号语言保持一致 -->
      <ol class="stage-rail">
        <li v-for="(item, index) in stages" :key="item.key">
          <button
            type="button"
            class="stage-rail__btn"
            :class="{ 'is-active': stage === item.key }"
            :aria-current="stage === item.key ? 'step' : undefined"
            @click="stage = item.key"
          >
            <span class="stage-rail__index">0{{ index + 1 }}</span>
            <span class="stage-rail__text">
              <span class="stage-rail__title">{{ t(item.labelKey) }}</span>
              <span class="stage-rail__desc">{{ t(item.descKey) }}</span>
            </span>
          </button>
        </li>
      </ol>

      <div class="demo-grid" :class="{ 'demo-grid--wide': stage === 'mindmap' }">
        <aside class="demo-side">
          <AppCard :title="t('demo.requirement')" :subtitle="data.requirement.source">
            <pre class="requirement">{{ data.requirement.text }}</pre>
          </AppCard>

          <AppCard :title="t('demo.dataset')" :subtitle="data.project.name">
            <dl class="metric-list">
              <div v-for="metric in metrics" :key="metric.key" class="metric">
                <dt>{{ t(metric.labelKey) }}</dt>
                <dd>{{ metric.value }}</dd>
              </div>
            </dl>
            <p class="dataset-note">{{ t('demo.tryHint') }}</p>
          </AppCard>
        </aside>

        <section class="demo-main">
          <!-- 01 需求解析 -->
          <AppCard v-if="stage === 'analysis'" :title="t('demo.analysis.title')">
            <p class="analysis-summary">{{ data.analysis.summary }}</p>

            <h3 class="block-title">{{ t('demo.analysis.rules') }}</h3>
            <ul class="rule-list">
              <li v-for="rule in data.analysis.rule_clauses" :key="rule.id" class="rule">
                <span class="rule__id">{{ rule.id }}</span>
                <span class="rule__modal">{{ rule.modal }}</span>
                <span class="rule__text">{{ rule.text }}</span>
              </li>
            </ul>

            <h3 class="block-title">{{ t('demo.analysis.risks') }}</h3>
            <ul class="risk-list">
              <li v-for="risk in data.analysis.risks" :key="risk.title" class="risk" :class="`risk--${risk.level}`">
                <div class="risk__head">
                  <span class="risk__level">{{ riskLabel(risk.level) }}</span>
                  <span class="risk__title">{{ risk.title }}</span>
                </div>
                <p class="risk__detail">{{ risk.detail }}</p>
              </li>
            </ul>
          </AppCard>

          <!-- 02 测试点脑图 -->
          <AppCard v-else-if="stage === 'mindmap'" :title="t('demo.mindmap.title')" flush>
            <template #extra>
              <span class="mindmap-hint">{{ t('demo.mindmap.hint') }}</span>
            </template>
            <div class="mindmap-canvas">
              <MindMapEditor :initial-data="data.mindmap" readonly theme="rt-dark" fit-view />
            </div>
          </AppCard>

          <!-- 03 测试用例 -->
          <AppCard v-else :title="t('demo.cases.title')" flush>
            <template #extra>
              <span class="case-total">{{ t('demo.cases.total', { count: filteredCases.length }) }}</span>
            </template>

            <div class="case-toolbar">
              <button
                type="button"
                class="case-chip"
                :class="{ 'is-active': priority === '' }"
                @click="priority = ''"
              >
                {{ t('demo.cases.all') }}
                <span class="case-chip__count">{{ cases.length }}</span>
              </button>
              <button
                v-for="item in priorityOptions"
                :key="item"
                type="button"
                class="case-chip"
                :class="{ 'is-active': priority === item }"
                @click="priority = item"
              >
                {{ item }}
                <span class="case-chip__count">{{ data.case_stats[item] }}</span>
              </button>
            </div>

            <ul class="case-list">
              <li v-for="item in filteredCases" :key="item.case_no" class="case">
                <header class="case__head">
                  <span class="case__no">{{ item.case_no }}</span>
                  <span class="case__priority" :class="`case__priority--${item.priority.toLowerCase()}`">
                    {{ item.priority }}
                  </span>
                  <h3 class="case__title">{{ item.title }}</h3>
                </header>

                <div class="case__meta">
                  <span>{{ item.module }}</span>
                  <span class="case__dot">·</span>
                  <span>{{ item.sub_function }}</span>
                  <span class="case__dot">·</span>
                  <span>{{ item.test_type }}</span>
                </div>

                <div class="case__body">
                  <div class="case__col">
                    <p class="case__label">{{ t('demo.cases.precondition') }}</p>
                    <ul class="case__bullets">
                      <li v-for="(line, i) in item.preconditions" :key="i">{{ line }}</li>
                    </ul>
                  </div>
                  <div class="case__col">
                    <p class="case__label">{{ t('demo.cases.steps') }}</p>
                    <ol class="case__steps">
                      <li v-for="(line, i) in item.steps" :key="i">{{ line }}</li>
                    </ol>
                  </div>
                </div>

                <p class="case__expected">
                  <span class="case__label">{{ t('demo.cases.expected') }}</span>
                  {{ item.expected_result }}
                </p>
              </li>
            </ul>
          </AppCard>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.demo-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.demo-badge {
  font-family: var(--rt-font-mono);
  letter-spacing: 0.04em;
}

/* ---- 阶段轨 ---- */
.stage-rail {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.stage-rail__btn {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 12px 14px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-surface);
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.18s ease, background 0.18s ease;
}

.stage-rail__btn:hover {
  border-color: var(--rt-border-strong);
}

.stage-rail__btn.is-active {
  border-color: var(--rt-primary-border);
  background: var(--rt-primary-soft);
}

.stage-rail__index {
  font-family: var(--rt-font-mono);
  font-size: 12px;
  color: var(--rt-text-3);
  letter-spacing: 0.08em;
}

.stage-rail__btn.is-active .stage-rail__index {
  color: var(--rt-primary-light);
}

.stage-rail__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.stage-rail__title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--rt-text);
}

.stage-rail__desc {
  font-size: 11.5px;
  color: var(--rt-text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* ---- 主体两栏 ---- */
.demo-grid {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

/* 脑图阶段占满整行：宽树在窄容器里只能缩到 0.5 倍，字会小到看不清。
   注意要写在 .demo-grid 之后并提高一级特异性，否则被基础两栏规则覆盖。 */
.demo-grid.demo-grid--wide {
  grid-template-columns: minmax(0, 1fr);
}

.demo-grid.demo-grid--wide .demo-side {
  display: none;
}

/* 脑图阶段占满整行：宽树在窄容器里只能缩到 0.5 倍，字会小到看不清。
   注意要写在 .demo-grid 之后并提高一级特异性，否则被基础两栏规则覆盖。 */
.demo-grid.demo-grid--wide {
  grid-template-columns: minmax(0, 1fr);
}

.demo-grid.demo-grid--wide .demo-side {
  display: none;
}

.demo-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  position: sticky;
  top: 16px;
}

.requirement {
  margin: 0;
  max-height: 420px;
  overflow: auto;
  padding: 12px 14px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-bg-deep);
  font-family: var(--rt-font-mono);
  font-size: 12px;
  line-height: 1.85;
  color: var(--rt-text-2);
  white-space: pre-wrap;
  word-break: break-word;
}

.metric-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin: 0;
}

.metric {
  padding: 10px 12px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-surface-muted);
}

.metric dt {
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.metric dd {
  margin: 4px 0 0;
  font-family: var(--rt-font-mono);
  font-size: 18px;
  font-weight: 600;
  color: var(--rt-text);
}

.dataset-note {
  margin: 12px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--rt-text-3);
}

/* ---- 01 解析 ---- */
.analysis-summary {
  margin: 0 0 18px;
  padding: 12px 14px;
  border-left: 2px solid var(--rt-primary);
  border-radius: 0 var(--rt-radius-md, 10px) var(--rt-radius-md, 10px) 0;
  background: var(--rt-primary-soft);
  font-size: 13px;
  line-height: 1.75;
  color: var(--rt-text-2);
}

.block-title {
  margin: 20px 0 10px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--rt-text-3);
}

.rule-list,
.risk-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rule {
  display: grid;
  grid-template-columns: 34px 52px minmax(0, 1fr);
  align-items: baseline;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-surface-muted);
}

.rule__id {
  font-family: var(--rt-font-mono);
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.rule__modal {
  justify-self: start;
  padding: 1px 7px;
  border: 1px solid var(--rt-info-border);
  border-radius: 999px;
  background: var(--rt-info-soft);
  font-size: 11px;
  color: var(--rt-info);
}

.rule__text {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--rt-text-2);
}

.risk {
  padding: 10px 12px;
  border: 1px solid var(--rt-border-soft);
  border-left-width: 2px;
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-surface-muted);
}

.risk--high {
  border-left-color: var(--rt-danger);
}

.risk--medium {
  border-left-color: var(--rt-warning);
}

.risk--low {
  border-left-color: var(--rt-neutral);
}

.risk__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.risk__level {
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11px;
  background: var(--rt-neutral-soft);
  color: var(--rt-neutral);
}

.risk--high .risk__level {
  background: var(--rt-danger-soft);
  color: var(--rt-danger);
}

.risk--medium .risk__level {
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.risk__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.risk__detail {
  margin: 6px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--rt-text-2);
}

/* ---- 02 脑图 ---- */
.mindmap-hint {
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.mindmap-canvas {
  height: 620px;
  border-top: 1px solid var(--rt-border-soft);
}

/* ---- 03 用例 ---- */
.case-total {
  font-family: var(--rt-font-mono);
  font-size: 12px;
  color: var(--rt-text-3);
}

.case-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--rt-border-soft);
}

.case-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--rt-border);
  border-radius: 999px;
  background: transparent;
  color: var(--rt-text-2);
  font-size: 12px;
  cursor: pointer;
}

.case-chip.is-active {
  border-color: var(--rt-primary-border);
  background: var(--rt-primary-soft);
  color: var(--rt-primary-light);
}

.case-chip__count {
  font-family: var(--rt-font-mono);
  font-size: 11px;
  color: var(--rt-text-3);
}

.case-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.case {
  padding: 16px;
  border-bottom: 1px solid var(--rt-border-soft);
}

.case:last-child {
  border-bottom: none;
}

.case__head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.case__no {
  font-family: var(--rt-font-mono);
  font-size: 12px;
  color: var(--rt-text-3);
}

.case__priority {
  padding: 1px 7px;
  border-radius: 999px;
  font-family: var(--rt-font-mono);
  font-size: 11px;
  border: 1px solid var(--rt-neutral-border);
  color: var(--rt-neutral);
}

.case__priority--p0 {
  border-color: var(--rt-danger-border);
  background: var(--rt-danger-soft);
  color: var(--rt-danger);
}

.case__priority--p1 {
  border-color: var(--rt-warning-border);
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.case__priority--p2 {
  border-color: var(--rt-info-border);
  background: var(--rt-info-soft);
  color: var(--rt-info);
}

.case__title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--rt-text);
}

.case__meta {
  margin: 6px 0 12px;
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.case__dot {
  margin: 0 6px;
}

.case__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
  gap: 18px;
}

.case__label {
  margin: 0 0 6px;
  font-size: 11px;
  letter-spacing: 0.05em;
  color: var(--rt-text-3);
}

.case__bullets,
.case__steps {
  margin: 0;
  padding-left: 16px;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--rt-text-2);
}

.case__expected {
  margin: 14px 0 0;
  padding: 10px 12px;
  border: 1px solid var(--rt-success-border);
  border-radius: var(--rt-radius-md, 10px);
  background: var(--rt-success-soft);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--rt-text);
}

.case__expected .case__label {
  color: var(--rt-success);
}

@media (max-width: 1100px) {
  .demo-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .demo-side {
    position: static;
  }

  .requirement {
    max-height: 240px;
  }

  .stage-rail {
    grid-template-columns: minmax(0, 1fr);
  }

  .case__body {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
