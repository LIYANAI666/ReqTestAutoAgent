<script setup lang="ts">
/**
 * 统一空状态：图标 + 标题 + 说明 + 可选操作按钮。
 */
import { FolderOpened } from '@element-plus/icons-vue'
import { t } from '@/i18n'

withDefaults(
  defineProps<{
    title?: string
    description?: string
    actionText?: string
    compact?: boolean
  }>(),
  { title: '', description: '', actionText: '', compact: false }
)

const emit = defineEmits<{ action: [] }>()
</script>

<template>
  <div class="rt-empty" :class="{ 'rt-empty--compact': compact }">
    <div class="rt-empty__icon">
      <slot name="icon">
        <el-icon><FolderOpened /></el-icon>
      </slot>
    </div>
    <p class="rt-empty__title">{{ title || t('common.empty') }}</p>
    <p v-if="description" class="rt-empty__desc">{{ description }}</p>
    <el-button v-if="actionText" type="primary" plain size="small" @click="emit('action')">
      {{ actionText }}
    </el-button>
    <slot />
  </div>
</template>

<style scoped>
.rt-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 56px 20px;
  text-align: center;
}

.rt-empty--compact {
  padding: 28px 16px;
}

.rt-empty__icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  margin-bottom: 4px;
  border-radius: var(--rt-radius-lg);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 26px;
}

.rt-empty__title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--rt-text);
}

.rt-empty__desc {
  margin: 0 0 6px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--rt-text-2);
  max-width: 460px;
}
</style>
