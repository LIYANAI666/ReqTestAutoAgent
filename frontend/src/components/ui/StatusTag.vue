<script setup lang="ts">
/**
 * 统一状态标签
 * - result：测试执行结果（未执行/通过/失败/阻塞）
 * - priority：用例优先级（P0-P3）
 * - project：项目/任务状态（草稿/进行中/已完成/已归档）
 * - plain：原样展示
 */
import { computed } from 'vue'
import { t } from '@/i18n'

type TagKind = 'result' | 'priority' | 'project' | 'plain'
type Tone = 'primary' | 'success' | 'warning' | 'danger' | 'neutral'

const props = withDefaults(
  defineProps<{
    value: string
    kind?: TagKind
    dot?: boolean
  }>(),
  { kind: 'plain', dot: false }
)

const RESULT_MAP: Record<string, { tone: Tone; key: string }> = {
  未执行: { tone: 'neutral', key: 'status.notRun' },
  not_run: { tone: 'neutral', key: 'status.notRun' },
  通过: { tone: 'success', key: 'status.pass' },
  passed: { tone: 'success', key: 'status.pass' },
  失败: { tone: 'danger', key: 'status.fail' },
  failed: { tone: 'danger', key: 'status.fail' },
  阻塞: { tone: 'warning', key: 'status.blocked' },
  blocked: { tone: 'warning', key: 'status.blocked' },
}

const PROJECT_MAP: Record<string, { tone: Tone; key: string }> = {
  draft: { tone: 'neutral', key: 'status.draft' },
  草稿: { tone: 'neutral', key: 'status.draft' },
  active: { tone: 'primary', key: 'status.active' },
  进行中: { tone: 'primary', key: 'status.active' },
  in_progress: { tone: 'primary', key: 'status.active' },
  completed: { tone: 'success', key: 'status.completed' },
  已完成: { tone: 'success', key: 'status.completed' },
  archived: { tone: 'neutral', key: 'status.archived' },
  已归档: { tone: 'neutral', key: 'status.archived' },
}

const PRIORITY_TONE: Record<string, Tone> = {
  P0: 'danger',
  P1: 'warning',
  P2: 'primary',
  P3: 'neutral',
}

const resolved = computed<{ tone: Tone; label: string }>(() => {
  const value = props.value ?? ''
  if (props.kind === 'priority') {
    return { tone: PRIORITY_TONE[value.toUpperCase()] ?? 'neutral', label: value || '-' }
  }
  if (props.kind === 'result') {
    const hit = RESULT_MAP[value]
    return { tone: hit?.tone ?? 'neutral', label: hit ? t(hit.key) : value || '-' }
  }
  if (props.kind === 'project') {
    const hit = PROJECT_MAP[value]
    return { tone: hit?.tone ?? 'neutral', label: hit ? t(hit.key) : value || '-' }
  }
  return { tone: 'neutral', label: value || '-' }
})
</script>

<template>
  <span class="rt-status-tag" :class="`rt-status-tag--${resolved.tone}`">
    <span v-if="dot" class="rt-status-tag__dot" aria-hidden="true"></span>
    {{ resolved.label }}
  </span>
</template>

<style scoped>
.rt-status-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: var(--rt-radius-sm);
  font-size: 12px;
  font-weight: 500;
  line-height: 1.6;
  white-space: nowrap;
  border: 1px solid transparent;
}

.rt-status-tag__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.rt-status-tag--primary {
  color: var(--rt-primary);
  background: var(--rt-primary-soft);
  border-color: rgba(37, 99, 235, 0.16);
}

.rt-status-tag--success {
  color: var(--rt-success);
  background: var(--rt-success-soft);
  border-color: rgba(22, 163, 74, 0.16);
}

.rt-status-tag--warning {
  color: var(--rt-warning);
  background: var(--rt-warning-soft);
  border-color: rgba(245, 158, 11, 0.2);
}

.rt-status-tag--danger {
  color: var(--rt-danger);
  background: var(--rt-danger-soft);
  border-color: rgba(239, 68, 68, 0.16);
}

.rt-status-tag--neutral {
  color: var(--rt-text-2);
  background: var(--rt-surface-muted);
  border-color: var(--rt-border);
}
</style>
