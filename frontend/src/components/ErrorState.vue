<script setup lang="ts">
import { icons } from '@/icons'

defineProps<{
  message?: string
  showRetry?: boolean
}>()

const emit = defineEmits<{
  retry: []
}>()
</script>

<template>
  <div class="error-state">
    <div class="error-icon-wrapper">
      <component :is="icons.AlertTriangleIcon" class="error-icon" />
    </div>
    <h3 class="error-title">加载失败</h3>
    <p class="error-message">{{ message || '数据加载失败，请检查网络连接后重试' }}</p>
    <button v-if="showRetry" class="retry-btn" @click="emit('retry')">
      <component :is="icons.RefreshIcon" class="w-4 h-4" />
      重新加载
    </button>
  </div>
</template>

<style scoped>
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  text-align: center;
}

.error-icon-wrapper {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: rgba(239, 68, 68, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 20px;
}

.error-icon {
  width: 36px;
  height: 36px;
  color: #ef4444;
}

.error-title {
  font-size: 18px;
  font-weight: 600;
  color: #1e293b;
  margin: 0 0 8px 0;
}

.error-message {
  font-size: 14px;
  color: #64748b;
  margin: 0 0 24px 0;
  max-width: 360px;
  line-height: 1.5;
}

.retry-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 24px;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  border: none;
  border-radius: 10px;
  color: white;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.retry-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
}
</style>