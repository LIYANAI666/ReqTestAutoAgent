<script setup lang="ts">
/**
 * 页面头部：面包屑 + 标题 + 描述 + 右侧操作区
 * 所有业务页面统一使用，避免各页自造标题样式。
 */
import type { PageBreadcrumb } from './types'

withDefaults(
  defineProps<{
    title: string
    description?: string
    breadcrumb?: PageBreadcrumb[]
  }>(),
  { description: '', breadcrumb: () => [] }
)
</script>

<template>
  <header class="rt-page-header">
    <el-breadcrumb v-if="breadcrumb.length" separator="/" class="rt-page-header__breadcrumb">
      <el-breadcrumb-item
        v-for="item in breadcrumb"
        :key="item.label"
        :to="item.to ? { path: item.to } : undefined"
      >
        {{ item.label }}
      </el-breadcrumb-item>
    </el-breadcrumb>

    <div class="rt-page-header__main">
      <div class="rt-page-header__text">
        <h1 class="rt-page-header__title">{{ title }}</h1>
        <p v-if="description" class="rt-page-header__desc">{{ description }}</p>
      </div>
      <div v-if="$slots.actions" class="rt-page-header__actions">
        <slot name="actions" />
      </div>
    </div>
  </header>
</template>

<style scoped>
.rt-page-header {
  margin-bottom: 20px;
}

.rt-page-header__breadcrumb {
  margin-bottom: 10px;
  font-size: 12px;
}

.rt-page-header__main {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.rt-page-header__title {
  margin: 0;
  font-size: 22px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--rt-text);
}

.rt-page-header__desc {
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--rt-text-2);
  max-width: 760px;
}

.rt-page-header__actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
</style>
