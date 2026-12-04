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

/* 状态图标：色调玻璃方块 + 外发光，比纯色圆角块更有"仪表"感 */
.rt-empty__icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  margin-bottom: 4px;
  border-radius: 16px;
  background: var(--rt-primary-soft);
  border: 1px solid var(--rt-primary-border);
  color: var(--rt-primary-light);
  font-size: 26px;
  box-shadow: 0 0 24px -4px rgba(59, 130, 246, 0.55);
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
  color: var(--rt-text-3);
  max-width: 460px;
}
</style>
