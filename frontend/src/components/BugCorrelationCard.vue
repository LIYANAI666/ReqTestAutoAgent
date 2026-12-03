<script setup lang="ts">
/**
 * 历史缺陷关联卡片
 *
 * 定位：不是缺陷管理系统，只做「按需求关联历史 BUG → 补充异常测试场景」这一件事。
 * 数据来源：
 * - 关联对象用 analysis_id（主流程只落 workflow_analyses，不建 requirements 记录）
 * - 历史 BUG 候选按 project_id 拉取，勾选后作为关联输入
 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { WarningFilled } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import { correlateBugs, listBugs, type BugRecord, type CorrelateResult } from '@/api/bugs'
import { t } from '@/i18n'

const props = withDefaults(
  defineProps<{
    analysisId?: string
    projectId?: string
  }>(),
  { analysisId: '', projectId: '' }
)

const candidates = ref<BugRecord[]>([])
const selectedIds = ref<string[]>([])
const loadingCandidates = ref(false)
const correlating = ref(false)
const result = ref<CorrelateResult | null>(null)
const errorText = ref('')

const canCorrelate = computed(() => Boolean(props.analysisId) && !correlating.value)

const severityType = (severity: string) => {
  const key = (severity || '').toUpperCase()
  if (['CRITICAL', 'BLOCKER', 'HIGH'].includes(key)) return 'danger'
  if (['MEDIUM'].includes(key)) return 'warning'
  return 'info'
}

async function loadCandidates() {
  if (!props.projectId) {
    candidates.value = []
    return
  }
  loadingCandidates.value = true
  try {
    const payload = await listBugs({ project_id: props.projectId, page_size: 50 })
    candidates.value = payload.items || []
  } catch {
    // 候选列表失败不阻断关联，用户仍可在无候选时直接关联
    candidates.value = []
  } finally {
    loadingCandidates.value = false
  }
}

async function runCorrelate() {
  if (!props.analysisId) return
  correlating.value = true
  errorText.value = ''
  try {
    const resp = await correlateBugs({
      analysis_id: props.analysisId,
      historical_bug_ids: selectedIds.value
    })
    if (!resp.success) {
      errorText.value = resp.message || t('bugs.correlateFailed')
      return
    }
    result.value = resp.data || null
    ElMessage.success(t('bugs.correlateDone'))
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    errorText.value = detail || t('bugs.correlateFailed')
  } finally {
    correlating.value = false
  }
}

watch(
  () => [props.projectId, props.analysisId],
  () => {
    result.value = null
    errorText.value = ''
    selectedIds.value = []
    loadCandidates()
  },
  { immediate: true }
)
</script>

<template>
  <AppCard :title="t('bugs.cardTitle')" :subtitle="t('bugs.cardSubtitle')">
    <template #icon>
      <el-icon class="bugs__icon"><WarningFilled /></el-icon>
    </template>
    <template #extra>
      <el-button size="small" type="primary" :loading="correlating" :disabled="!canCorrelate" @click="runCorrelate">
        {{ t('bugs.correlate') }}
      </el-button>
    </template>

    <p v-if="!analysisId" class="bugs__hint">{{ t('bugs.needAnalysis') }}</p>

    <template v-else>
      <div v-if="loadingCandidates" class="bugs__hint">{{ t('common.loading') }}</div>

      <div v-else-if="candidates.length" class="bugs__candidates">
        <p class="bugs__label">{{ t('bugs.pickHistory') }}</p>
        <el-checkbox-group v-model="selectedIds" class="bugs__checkbox-group">
          <el-checkbox v-for="item in candidates" :key="item.bug_id" :value="item.bug_id" class="bugs__checkbox">
            <el-tag size="small" :type="severityType(item.severity)" class="bugs__tag">{{ item.severity }}</el-tag>
            <span class="bugs__bug-title">{{ item.title }}</span>
          </el-checkbox>
        </el-checkbox-group>
      </div>

      <p v-else class="bugs__hint">{{ t('bugs.noHistory') }}</p>

      <el-alert v-if="errorText" type="error" :closable="false" :title="errorText" class="bugs__alert" />

      <div v-if="result" class="bugs__result">
        <div class="bugs__summary">
          <span class="bugs__stat">
            {{ t('bugs.similarCount') }}<strong>{{ result.similar_bugs?.length || 0 }}</strong>
          </span>
          <span class="bugs__stat">
            {{ t('bugs.exceptionCount') }}<strong>{{ result.exception_test_cases?.length || 0 }}</strong>
          </span>
          <el-tag v-if="result.risk_assessment?.risk_level" size="small" type="warning">
            {{ t('bugs.riskLevel') }}：{{ result.risk_assessment.risk_level }}
          </el-tag>
        </div>

        <ul v-if="result.risk_assessment?.recommendations?.length" class="bugs__list">
          <li v-for="(item, idx) in result.risk_assessment.recommendations" :key="`rec-${idx}`">{{ item }}</li>
        </ul>

        <el-collapse v-if="result.exception_test_cases?.length" class="bugs__collapse">
          <el-collapse-item :title="t('bugs.exceptionCases')" name="cases">
            <ul class="bugs__list">
              <li v-for="(item, idx) in result.exception_test_cases" :key="`case-${idx}`">
                <strong>{{ item.title }}</strong>
                <span v-if="item.priority" class="bugs__meta"> · {{ item.priority }}</span>
                <div v-if="item.expected_result" class="bugs__meta">{{ item.expected_result }}</div>
              </li>
            </ul>
          </el-collapse-item>
        </el-collapse>
      </div>
    </template>
  </AppCard>
</template>

<style scoped>
.bugs__icon {
  color: var(--rt-warning);
}

.bugs__hint {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text-2);
}

.bugs__label {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.bugs__checkbox-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 180px;
  overflow-y: auto;
}

.bugs__checkbox {
  height: auto;
  align-items: center;
}

.bugs__tag {
  margin-right: 6px;
}

.bugs__bug-title {
  font-size: 13px;
  color: var(--rt-text);
}

.bugs__alert {
  margin-top: 12px;
}

.bugs__result {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--rt-border-soft);
}

.bugs__summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
  font-size: 13px;
  color: var(--rt-text-2);
}

.bugs__stat strong {
  margin-left: 4px;
  color: var(--rt-text);
}

.bugs__list {
  margin: 10px 0 0;
  padding-left: 18px;
  font-size: 13px;
  color: var(--rt-text-2);
  line-height: 1.7;
}

.bugs__meta {
  color: var(--rt-text-3);
  font-size: 12px;
}

.bugs__collapse {
  margin-top: 8px;
}
</style>
