<script setup lang="ts">
/**
 * 通用内容卡片：统一的标题区、右侧操作槽与内边距。
 */
withDefaults(
  defineProps<{
    title?: string
    subtitle?: string
    /** 内容区取消默认内边距，交给内部表格/画布自管理 */
    flush?: boolean
    /** 可点击卡片（快捷入口等） */
    interactive?: boolean
  }>(),
  { title: '', subtitle: '', flush: false, interactive: false }
)
</script>

<template>
  <section class="rt-card" :class="{ 'rt-card--interactive': interactive }">
    <header v-if="title || subtitle || $slots.extra" class="rt-card__header">
      <div class="rt-card__heading">
        <slot name="icon" />
        <div class="rt-card__heading-text">
          <h2 v-if="title" class="rt-card__title">{{ title }}</h2>
          <p v-if="subtitle" class="rt-card__subtitle">{{ subtitle }}</p>
        </div>
      </div>
      <div v-if="$slots.extra" class="rt-card__extra">
        <slot name="extra" />
      </div>
    </header>

    <div class="rt-card__body" :class="{ 'rt-card__body--flush': flush }">
      <slot />
    </div>

    <footer v-if="$slots.footer" class="rt-card__footer">
      <slot name="footer" />
    </footer>
  </section>
</template>

<style scoped>
.rt-card {
  display: flex;
  flex-direction: column;
  background: var(--rt-surface);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  box-shadow: var(--rt-shadow-sm);
  min-width: 0;
}

.rt-card--interactive {
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.rt-card--interactive:hover {
  border-color: var(--rt-primary-light);
  box-shadow: var(--rt-shadow-md);
}

.rt-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--rt-border-soft);
}

.rt-card__heading {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.rt-card__heading-text {
  min-width: 0;
}

.rt-card__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text);
}

.rt-card__subtitle {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--rt-text-3);
}

.rt-card__extra {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.rt-card__body {
  padding: 20px;
  flex: 1;
  min-width: 0;
}

.rt-card__body--flush {
  padding: 0;
}

.rt-card__footer {
  padding: 14px 20px;
  border-top: 1px solid var(--rt-border-soft);
}
</style>
