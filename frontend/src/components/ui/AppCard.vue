<script setup lang="ts">
/**
 * 通用内容卡片：统一的标题区、右侧操作槽与内边距。
 *
 * 表面（玻璃填充 / 发丝描边 / 顶部流光）由全局 `.rt-panel` 提供，
 * 本组件只负责结构与排布 —— 全站卡片共用同一套面板配方，不各自造一套。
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
  <section class="rt-card rt-panel" :class="{ 'rt-card--interactive': interactive }">
    <header v-if="title || subtitle || $slots.extra" class="rt-card__header">
      <div class="rt-card__heading">
        <slot name="icon" />
        <div class="rt-card__heading-text">
          <h2 v-if="title" class="rt-card__title rt-panel-title">{{ title }}</h2>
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
/* 只做排布：表面观感全部来自 .rt-panel，避免两处定义互相打架 */
.rt-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.rt-card--interactive {
  cursor: pointer;
}

.rt-card--interactive:hover {
  border-color: var(--rt-border-strong);
  box-shadow: var(--rt-shadow-lg), inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.rt-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--rt-divider);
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
  font-size: 14.5px;
  line-height: 22px;
  font-weight: 600;
  color: var(--rt-text);
  letter-spacing: 0.01em;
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
  border-top: 1px solid var(--rt-divider);
}
</style>
