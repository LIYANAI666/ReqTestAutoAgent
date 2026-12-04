<script setup lang="ts">
/**
 * 统一加载态：spinner 或骨架屏两种形态。
 */
import { t } from '@/i18n'

withDefaults(
  defineProps<{
    text?: string
    variant?: 'spinner' | 'skeleton'
    rows?: number
  }>(),
  { text: '', variant: 'spinner', rows: 4 }
)
</script>

<template>
  <div v-if="variant === 'spinner'" class="rt-loading" role="status" aria-live="polite">
    <span class="rt-loading__spinner" aria-hidden="true"></span>
    <span class="rt-loading__text">{{ text || t('common.loading') }}</span>
  </div>

  <div v-else class="rt-skeleton" role="status" aria-live="polite">
    <div v-for="row in rows" :key="row" class="rt-skeleton__row">
      <span class="rt-skeleton__bar" :style="{ width: `${92 - row * 6}%` }"></span>
    </div>
    <span class="sr-only">{{ text || t('common.loading') }}</span>
  </div>
</template>

<style scoped>
.rt-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 48px 20px;
  color: var(--rt-text-3);
  font-size: 13px;
}

.rt-loading__spinner {
  width: 18px;
  height: 18px;
  border: 2px solid var(--rt-border);
  border-top-color: var(--rt-primary);
  border-radius: 50%;
  animation: rt-spin 0.7s linear infinite;
}

@keyframes rt-spin {
  to {
    transform: rotate(360deg);
  }
}

.rt-skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 20px;
}

.rt-skeleton__row {
  display: flex;
}

.rt-skeleton__bar {
  display: block;
  height: 12px;
  border-radius: var(--rt-radius-sm);
  /* 深色骨架：底色是极淡的白，扫过的高光带一点蓝，避免在黑底上闪成一块灰斑 */
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.04) 25%,
    rgba(96, 165, 250, 0.14) 37%,
    rgba(255, 255, 255, 0.04) 63%
  );
  background-size: 400% 100%;
  animation: rt-shimmer 1.4s ease infinite;
}

@keyframes rt-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
