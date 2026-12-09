<script setup lang="ts">
/**
 * 左侧导航栏
 * - 折叠时只保留图标，展开时展示文案与用户卡片；
 * - 高亮按最长路径前缀匹配，保证 /projects/new 与 /projects 不误判。
 * - 视觉：void black 轨道 + 品牌光晕 + 玻璃选中行（青色定位条）。
 */
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  Connection,
  Cpu,
  DocumentAdd,
  Finished,
  FolderOpened,
  HomeFilled,
  MagicStick,
  Operation,
  Reading,
  Setting,
  Share,
  SwitchButton,
  Tickets,
  User
} from '@element-plus/icons-vue'
import { useI18n } from '@/i18n'
import { useUserStore } from '@/stores/user'

defineProps<{ collapsed: boolean }>()

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { t } = useI18n()

const groups = [
  {
    key: 'nav.groupWork',
    items: [
      { path: '/dashboard', labelKey: 'nav.dashboard', icon: HomeFilled },
      { path: '/projects', labelKey: 'nav.projects', icon: FolderOpened },
      { path: '/projects/new', labelKey: 'nav.projectCreate', icon: DocumentAdd },
      { path: '/analysis', labelKey: 'nav.analysis', icon: MagicStick },
      { path: '/mindmap', labelKey: 'nav.mindmap', icon: Share },
      { path: '/mindmap-review', labelKey: 'nav.workflow', icon: Connection },
      { path: '/testcases', labelKey: 'nav.cases', icon: Tickets },
      { path: '/test-runs', labelKey: 'nav.testRuns', icon: Finished },
      { path: '/automation', labelKey: 'nav.automation', icon: Operation }
    ]
  },
  {
    key: 'nav.groupSystem',
    items: [
      { path: '/models', labelKey: 'nav.models', icon: Cpu },
      { path: '/guide', labelKey: 'nav.guide', icon: Reading },
      { path: '/settings', labelKey: 'nav.settings', icon: Setting }
    ]
  }
]

const allPaths = groups.flatMap((group) => group.items.map((item) => item.path))

const activePath = computed(() => {
  let matched = ''
  for (const path of allPaths) {
    if (route.path === path || route.path.startsWith(`${path}/`)) {
      if (path.length > matched.length) matched = path
    }
  }
  return matched
})

const displayName = computed(() => {
  const user = userStore.user
  return user?.nickname || user?.username || t('common.empty')
})

const roleLabel = computed(() => {
  const role = userStore.user?.role
  if (role === 'admin') return t('role.admin')
  if (role === 'tester') return t('role.tester')
  if (role === 'guest') return t('role.guest')
  return t('role.user')
})

const avatarUrl = computed(() => userStore.user?.avatar_url || '')

function navigate(path: string) {
  if (route.path !== path) router.push(path)
}

async function handleCommand(command: string) {
  if (command === 'profile') {
    router.push('/profile')
    return
  }
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm(t('top.logoutConfirm'), t('top.logout'), {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      })
    } catch {
      return
    }
    userStore.logout()
    ElMessage.success(t('top.logoutSuccess'))
    router.push('/login')
  }
}
</script>

<template>
  <aside class="rt-sidebar" :class="{ 'is-collapsed': collapsed }" aria-label="Main navigation">
    <div class="rt-sidebar__brand" @click="navigate('/dashboard')">
      <!-- 品牌标：裸字形，不加色块底。发光在描边本身（drop-shadow），
           这样读起来是"一道通电的走线"，而不是"图标贴在方块里"的模板感。 -->
      <span class="rt-sidebar__mark" aria-hidden="true">
        <svg class="rt-sidebar__glyph" viewBox="0 0 32 32" width="28" height="28">
          <path
            class="rt-sidebar__trace"
            d="M16 3.2 27.4 9.8v12.4L16 28.8 4.6 22.2V9.8z"
            fill="none"
            stroke="currentColor"
            stroke-width="1.7"
            stroke-linejoin="round"
            stroke-dasharray="4 20"
          />
          <path
            d="M16 3.2 27.4 9.8v12.4L16 28.8 4.6 22.2V9.8z"
            fill="none"
            stroke="currentColor"
            stroke-width="1.15"
            stroke-linejoin="round"
            opacity="0.5"
          />
          <circle class="rt-sidebar__pulse" cx="16" cy="16" r="2.5" fill="currentColor" />
        </svg>
      </span>
      <div v-if="!collapsed" class="rt-sidebar__brand-text">
        <span class="rt-sidebar__name">{{ t('app.name') }}</span>
        <span class="rt-sidebar__tagline">{{ t('app.tagline') }}</span>
      </div>
    </div>

    <nav class="rt-sidebar__nav">
      <div v-for="group in groups" :key="group.key" class="rt-sidebar__group">
        <p v-if="!collapsed" class="rt-sidebar__group-title">{{ t(group.key) }}</p>
        <button
          v-for="item in group.items"
          :key="item.path"
          type="button"
          class="rt-nav-item"
          :class="{ 'is-active': activePath === item.path, 'is-collapsed': collapsed }"
          :title="collapsed ? t(item.labelKey) : undefined"
          :aria-current="activePath === item.path ? 'page' : undefined"
          @click="navigate(item.path)"
        >
          <el-icon class="rt-nav-item__icon"><component :is="item.icon" /></el-icon>
          <span v-if="!collapsed" class="rt-nav-item__label">{{ t(item.labelKey) }}</span>
        </button>
      </div>
    </nav>

    <div class="rt-sidebar__footer">
      <button v-if="!collapsed" type="button" class="rt-demo-card" @click="router.push('/demo')">
        <span class="rt-demo-card__title">{{ t('nav.demoTitle') }}</span>
        <span class="rt-demo-card__desc">{{ t('nav.demoDesc') }}</span>
        <span class="rt-demo-card__action">{{ t('nav.demoAction') }} →</span>
      </button>

      <el-dropdown trigger="click" placement="top-start" @command="handleCommand">
        <button type="button" class="rt-user-card" :title="collapsed ? displayName : undefined">
          <span class="rt-user-card__avatar">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" />
            <el-icon v-else><User /></el-icon>
          </span>
          <span v-if="!collapsed" class="rt-user-card__meta">
            <span class="rt-user-card__name">{{ displayName }}</span>
            <span class="rt-user-card__role">{{ roleLabel }}</span>
          </span>
          <el-icon v-if="!collapsed" class="rt-user-card__arrow"><ArrowDown /></el-icon>
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="profile">
              <el-icon><User /></el-icon>{{ t('top.profile') }}
            </el-dropdown-item>
            <el-dropdown-item command="logout" divided>
              <el-icon><SwitchButton /></el-icon>{{ t('top.logout') }}
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </aside>
</template>

<style scoped>
.rt-sidebar {
  display: flex;
  flex-direction: column;
  width: var(--rt-sidebar-width);
  flex-shrink: 0;
  background: var(--rt-sidebar-bg);
  color: var(--rt-sidebar-text);
  transition: width 0.2s ease;
  overflow: hidden;
  position: relative;
}

/* 右边缘：1px 蓝色渐变接缝。没有这条接缝，侧栏会溶进画布，整个应用失去轮廓。 */
.rt-sidebar::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(
    180deg,
    rgba(96, 165, 250, 0.55) 0%,
    rgba(96, 165, 250, 0.14) 34%,
    rgba(120, 170, 255, 0.06) 74%,
    transparent 100%
  );
  pointer-events: none;
  z-index: 2;
}

.rt-sidebar.is-collapsed {
  width: var(--rt-sidebar-width-collapsed);
}

/* 品牌区背后的一团冷光：让轨道顶部有光源，而不是一条平黑带 */
.rt-sidebar::before {
  content: '';
  position: absolute;
  top: -120px;
  left: -60px;
  width: 320px;
  height: 320px;
  background: radial-gradient(circle, rgba(37, 99, 235, 0.3) 0%, transparent 68%);
  pointer-events: none;
  z-index: 0;
}

.rt-sidebar__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 64px;
  padding: 0 16px;
  cursor: pointer;
  border-bottom: 1px solid var(--rt-sidebar-divider);
  flex: 0 0 64px;
  overflow: hidden;
  position: relative;
  z-index: 1;
}

.rt-sidebar.is-collapsed .rt-sidebar__brand {
  justify-content: center;
  padding: 0;
}

/* 裸字形：无底色、无圆角、无内高光 —— 一旦加回去就退回"贴纸"观感 */
.rt-sidebar__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex: 0 0 30px;
  color: #ffffff;
}

.rt-sidebar__glyph {
  display: block;
  filter: drop-shadow(0 0 6px rgba(96, 165, 250, 0.85));
}

/* 4px 高光沿走线每 24px 循环一次，让品牌标读作"活信号"；
   底层描边不动，所以静态截图或减弱动效时字形依然完整 */
.rt-sidebar__trace {
  animation: rt-trace 3.4s linear infinite;
}

@keyframes rt-trace {
  from {
    stroke-dashoffset: 0;
  }
  to {
    stroke-dashoffset: -24;
  }
}

.rt-sidebar__pulse {
  animation: rt-pulse 2.8s ease-in-out infinite;
}

@keyframes rt-pulse {
  0%,
  100% {
    opacity: 0.72;
  }
  50% {
    opacity: 1;
  }
}

.rt-sidebar__brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.rt-sidebar__name {
  font-size: 14px;
  font-weight: 600;
  color: #ffffff;
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.rt-sidebar__tagline {
  font-size: 11px;
  color: var(--rt-sidebar-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-sidebar__nav {
  flex: 1;
  padding: 12px;
  overflow-y: auto;
  overflow-x: hidden;
  position: relative;
  z-index: 1;
}

.rt-sidebar__group + .rt-sidebar__group {
  margin-top: 14px;
}

/* 分组标题按"仪表标签"排版：小字号 + 拉开字距 + 大写 */
.rt-sidebar__group-title {
  margin: 0 0 6px;
  padding: 0 12px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(147, 165, 191, 0.62);
}

.rt-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  height: 42px;
  padding: 0 12px;
  margin-bottom: 4px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--rt-sidebar-text);
  font-size: 13.5px;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  position: relative;
  transition: background var(--rt-transition), color var(--rt-transition),
    box-shadow var(--rt-transition);
}

.rt-sidebar.is-collapsed .rt-nav-item {
  justify-content: center;
  padding: 0;
}

.rt-nav-item:hover {
  background: var(--rt-sidebar-hover);
  color: #eaf1ff;
}

.rt-nav-item:focus-visible {
  outline: 2px solid var(--rt-accent);
  outline-offset: -2px;
}

/**
 * 选中态：void black 上的"被点亮的玻璃"。
 * 四件事让它成为玻璃而不是色块 —— 半透明蓝填充（轨道仍透得出来）、
 * 左上角高光、1px 内发丝线 + 更亮的顶边、外发光把行抬离轨道。
 * 青色竖条保留为位置标记。
 */
.rt-nav-item.is-active {
  background-color: var(--rt-sidebar-active);
  background-image: linear-gradient(
      100deg,
      var(--rt-sidebar-glass-sheen) 0%,
      rgba(34, 211, 238, 0.1) 46%,
      rgba(255, 255, 255, 0.02) 100%
    ),
    radial-gradient(120% 140% at 0% 0%, rgba(255, 255, 255, 0.2) 0%, rgba(255, 255, 255, 0) 58%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  backdrop-filter: blur(16px) saturate(160%);
  color: #ffffff;
  font-weight: 600;
  box-shadow: inset 0 0 0 1px var(--rt-sidebar-glass-edge),
    inset 0 1px 0 rgba(255, 255, 255, 0.3), 0 8px 22px -6px rgba(37, 99, 235, 0.65);
}

.rt-nav-item.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 9px;
  bottom: 9px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: linear-gradient(180deg, #7dd3fc, var(--rt-sidebar-accent));
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.9);
}

.rt-nav-item.is-active .rt-nav-item__icon {
  color: #bae6fd;
  filter: drop-shadow(0 0 6px rgba(56, 189, 248, 0.6));
}

/* 折叠态：竖条会压在居中的图标上 */
.rt-nav-item.is-collapsed::before {
  display: none;
}

.rt-nav-item__icon {
  font-size: 16px;
  flex: 0 0 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color var(--rt-transition), filter var(--rt-transition);
}

.rt-nav-item__label {
  flex: 1 1 auto;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-sidebar__footer {
  padding: 10px;
  border-top: 1px solid var(--rt-sidebar-divider);
  flex-shrink: 0;
  position: relative;
  z-index: 1;
}

.rt-demo-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 12px;
  margin-bottom: 10px;
  border: 1px solid var(--rt-primary-border);
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.14);
  color: #dbeafe;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.rt-demo-card:hover {
  background: rgba(59, 130, 246, 0.24);
  border-color: rgba(96, 165, 250, 0.55);
}

.rt-demo-card__title {
  font-size: 12.5px;
  font-weight: 600;
  color: #ffffff;
}

.rt-demo-card__desc {
  font-size: 11px;
  line-height: 1.5;
  color: rgba(219, 234, 254, 0.78);
}

.rt-demo-card__action {
  margin-top: 2px;
  font-size: 11px;
  color: var(--rt-primary-light);
}

.rt-user-card {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 8px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--rt-sidebar-text);
  font-family: inherit;
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.rt-sidebar.is-collapsed .rt-user-card {
  justify-content: center;
  padding: 8px 0;
}

.rt-user-card:hover {
  background: var(--rt-sidebar-hover);
  border-color: var(--rt-sidebar-divider);
}

.rt-user-card__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(96, 165, 250, 0.18);
  border: 1px solid rgba(96, 165, 250, 0.34);
  color: #dbeafe;
  overflow: hidden;
  flex-shrink: 0;
  font-size: 15px;
}

.rt-user-card__avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.rt-user-card__meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  text-align: left;
}

.rt-user-card__name {
  font-size: 13px;
  color: #ffffff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-user-card__role {
  font-size: 11px;
  color: rgba(147, 165, 191, 0.85);
}

.rt-user-card__arrow {
  margin-left: auto;
  font-size: 12px;
}
</style>
