<script setup lang="ts">
/**
 * 统一错误态（保留原有 props / emit 契约，供既有页面继续使用）。
 */
import { WarningFilled } from '@element-plus/icons-vue'
import { t } from '@/i18n'

withDefaults(
  defineProps<{
    message?: string
    showRetry?: boolean
  }>(),
  { message: '', showRetry: false }
)

const emit = defineEmits<{
  retry: []
}>()
</script>

<template>
  <div class="error-state">
    <div class="error-icon-wrapper">
      <el-icon class="error-icon"><WarningFilled /></el-icon>
    </div>
    <p class="error-title">{{ t('common.error') }}</p>
    <p class="error-message">{{ message || t('common.error') }}</p>
    <el-button v-if="showRetry" type="primary" plain size="small" @click="emit('retry')">
      {{ t('common.retry') }}
    </el-button>
  </div>
</template>

<style scoped>
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 52px 20px;
  text-align: center;
}

.error-icon-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  margin-bottom: 14px;
  border-radius: 16px;
  background: var(--rt-danger-soft);
  border: 1px solid var(--rt-danger-border);
  box-shadow: 0 0 24px -4px rgba(251, 113, 133, 0.45);
}

.error-icon {
  font-size: 26px;
  color: var(--rt-danger);
}

.error-title {
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--rt-text);
}

.error-message {
  margin: 0 0 16px;
  max-width: 420px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--rt-text-3);
}
</style>
