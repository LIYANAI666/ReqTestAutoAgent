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
/**
 * 胶囊是"色调玻璃"：12–16% 色调填充 + 色调文字 + 色调描边。
 * 浅色主题那种实心粉彩小标签放在深蓝上会刺眼，所以一律改成半透明。
 */
.rt-status-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 22px;
  padding: 0 9px;
  border-radius: var(--rt-radius-pill);
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
  white-space: nowrap;
  vertical-align: middle;
  border: 1px solid transparent;
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
}

/* 圆点承载满强度色调，即使标签文字刻意低对比也能一眼扫出色调 */
.rt-status-tag__dot {
  width: 5px;
  height: 5px;
  flex: 0 0 5px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 6px currentColor;
}

.rt-status-tag--primary {
  color: var(--rt-primary-light);
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
}

.rt-status-tag--success {
  color: var(--rt-success);
  background: var(--rt-success-soft);
  border-color: var(--rt-success-border);
}

.rt-status-tag--warning {
  color: var(--rt-warning-text);
  background: var(--rt-warning-soft);
  border-color: var(--rt-warning-border);
}

.rt-status-tag--danger {
  color: var(--rt-danger);
  background: var(--rt-danger-soft);
  border-color: var(--rt-danger-border);
}

.rt-status-tag--neutral {
  color: var(--rt-neutral);
  background: var(--rt-neutral-soft);
  border-color: var(--rt-neutral-border);
}
</style>
