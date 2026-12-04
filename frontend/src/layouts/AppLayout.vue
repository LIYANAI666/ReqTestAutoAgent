<script setup lang="ts">
/**
 * 应用外壳：左侧导航 + 顶部栏 + 自适应内容区
 * - 桌面端折叠状态持久化到 localStorage；
 * - 900px 以下侧栏切换为抽屉式覆盖层。
 * - 内容区承载深空画布（光晕 + 点阵），是整页的光源。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import SidebarNav from './SidebarNav.vue'
import TopBar from './TopBar.vue'

const route = useRoute()

const COLLAPSE_KEY = 'rt_sidebar_collapsed'

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === '1'
  } catch {
    return false
  }
}

const collapsed = ref(readCollapsed())
const isMobile = ref(false)
const mobileOpen = ref(false)

let mediaQuery: MediaQueryList | null = null

function syncViewport(event: MediaQueryList | MediaQueryListEvent) {
  isMobile.value = event.matches
  if (event.matches) mobileOpen.value = false
}

onMounted(() => {
  mediaQuery = window.matchMedia('(max-width: 900px)')
  syncViewport(mediaQuery)
  mediaQuery.addEventListener('change', syncViewport)
})

onBeforeUnmount(() => {
  mediaQuery?.removeEventListener('change', syncViewport)
})

// 移动端切换页面后自动收起抽屉
watch(
  () => route.path,
  () => {
    mobileOpen.value = false
  }
)

const effectiveCollapsed = computed(() => (isMobile.value ? false : collapsed.value))

function toggleSidebar() {
  if (isMobile.value) {
    mobileOpen.value = !mobileOpen.value
    return
  }
  collapsed.value = !collapsed.value
  try {
    localStorage.setItem(COLLAPSE_KEY, collapsed.value ? '1' : '0')
  } catch {
    // 持久化失败不影响当前会话
  }
}
</script>

<template>
  <div class="rt-shell" :class="{ 'is-mobile': isMobile, 'is-mobile-open': mobileOpen }">
    <div
      v-if="isMobile && mobileOpen"
      class="rt-shell__backdrop"
      aria-hidden="true"
      @click="mobileOpen = false"
    ></div>

    <SidebarNav class="rt-shell__sidebar" :collapsed="effectiveCollapsed" />

    <div class="rt-shell__body">
      <TopBar :collapsed="effectiveCollapsed" @toggle="toggleSidebar" />
      <main class="rt-content rt-canvas" role="main">
        <div class="rt-content__inner">
          <router-view v-slot="{ Component, route }">
            <transition name="page-fade" mode="out-in">
              <component :is="Component" :key="route.path" />
            </transition>
          </router-view>
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.rt-shell {
  display: flex;
  height: 100vh;
  width: 100%;
  overflow: hidden;
  background: var(--rt-bg);
}

.rt-shell__sidebar {
  transition: transform 0.2s ease, width 0.2s ease;
}

.rt-shell__body {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  /* 画布由内容区绘制，外壳只做底色，避免侧栏也被点阵覆盖 */
  background: var(--rt-bg);
}

/* 滚动容器：画布背景固定到视口，滚动时内容在光晕上滑过 */
.rt-content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--rt-content-padding);
}

/* 内容最宽 1600px 居中：超宽屏上表格行不会被拉成一条细线 */
.rt-content__inner {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: var(--rt-content-max);
  margin: 0 auto;
}

.rt-shell__backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(3, 6, 13, 0.72);
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
}

/* 移动端：侧栏抽屉化 */
.rt-shell.is-mobile .rt-shell__sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  z-index: 60;
  transform: translateX(-100%);
  box-shadow: var(--rt-shadow-lg);
}

.rt-shell.is-mobile.is-mobile-open .rt-shell__sidebar {
  transform: translateX(0);
}

@media (max-width: 1280px) {
  .rt-content {
    padding: 18px;
  }
}

@media (max-width: 900px) {
  .rt-content {
    padding: 14px;
  }
}
</style>
