<script setup lang="ts">
/**
 * 左侧导航栏
 * - 折叠时只保留图标，展开时展示文案与用户卡片；
 * - 高亮按最长路径前缀匹配，保证 /projects/new 与 /projects 不误判。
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
  Reading,
  Setting,
  Share,
  SwitchButton,
  Tickets,
  User
} from '@element-plus/icons-vue'
import { useI18n } from '@/i18n'
import { useUserStore } from '@/stores/user'
import { openDemoNotice } from '@/composables/demoMode'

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
      { path: '/test-runs', labelKey: 'nav.testRuns', icon: Finished }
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
      <span class="rt-sidebar__mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20">
          <path
            d="M12 2.6l2.05 5.35L19.4 10l-5.35 2.05L12 17.4l-2.05-5.35L4.6 10l5.35-2.05z"
            fill="currentColor"
          />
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
          :class="{ 'is-active': activePath === item.path }"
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
      <button v-if="!collapsed" type="button" class="rt-demo-card" @click="openDemoNotice">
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
  background: linear-gradient(180deg, var(--rt-sidebar-bg) 0%, var(--rt-sidebar-bg-2) 100%);
  color: var(--rt-sidebar-text);
  transition: width 0.2s ease;
  overflow: hidden;
}

.rt-sidebar.is-collapsed {
  width: var(--rt-sidebar-width-collapsed);
}

.rt-sidebar__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: var(--rt-header-height);
  padding: 0 18px;
  cursor: pointer;
  border-bottom: 1px solid var(--rt-sidebar-divider);
  flex-shrink: 0;
}

.rt-sidebar.is-collapsed .rt-sidebar__brand {
  justify-content: center;
  padding: 0;
}

.rt-sidebar__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--rt-gradient-primary);
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4);
}

.rt-sidebar__brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.rt-sidebar__name {
  font-size: 14px;
  font-weight: 600;
  color: #fff;
  letter-spacing: 0.2px;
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
  padding: 12px 10px;
  overflow-y: auto;
  overflow-x: hidden;
}

.rt-sidebar__group + .rt-sidebar__group {
  margin-top: 14px;
}

.rt-sidebar__group-title {
  margin: 0 0 6px;
  padding: 0 10px;
  font-size: 11px;
  letter-spacing: 0.4px;
  color: rgba(167, 182, 206, 0.7);
}

.rt-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  margin-bottom: 2px;
  border: 0;
  border-radius: var(--rt-radius-md);
  background: transparent;
  color: var(--rt-sidebar-text);
  font-size: 13.5px;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s ease, color 0.18s ease;
  position: relative;
}

.rt-sidebar.is-collapsed .rt-nav-item {
  justify-content: center;
  padding: 10px 0;
}

.rt-nav-item:hover {
  background: var(--rt-sidebar-hover);
  color: #fff;
}

.rt-nav-item.is-active {
  background: var(--rt-sidebar-active);
  color: var(--rt-sidebar-text-active);
  font-weight: 500;
}

.rt-nav-item.is-active::before {
  content: '';
  position: absolute;
  left: -10px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 0 3px 3px 0;
  background: var(--rt-primary-light);
}

.rt-nav-item__icon {
  font-size: 16px;
  flex-shrink: 0;
}

.rt-nav-item__label {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-sidebar__footer {
  padding: 10px;
  border-top: 1px solid var(--rt-sidebar-divider);
  flex-shrink: 0;
}

.rt-demo-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 12px;
  margin-bottom: 10px;
  border: 1px solid rgba(96, 165, 250, 0.28);
  border-radius: var(--rt-radius-md);
  background: rgba(37, 99, 235, 0.16);
  color: #dbeafe;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s ease;
}

.rt-demo-card:hover {
  background: rgba(37, 99, 235, 0.26);
}

.rt-demo-card__title {
  font-size: 12.5px;
  font-weight: 600;
  color: #fff;
}

.rt-demo-card__desc {
  font-size: 11px;
  line-height: 1.5;
  color: rgba(219, 234, 254, 0.8);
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
  border: 0;
  border-radius: var(--rt-radius-md);
  background: transparent;
  color: var(--rt-sidebar-text);
  font-family: inherit;
  cursor: pointer;
  transition: background 0.18s ease;
}

.rt-sidebar.is-collapsed .rt-user-card {
  justify-content: center;
  padding: 8px 0;
}

.rt-user-card:hover {
  background: var(--rt-sidebar-hover);
}

.rt-user-card__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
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
  color: #fff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-user-card__role {
  font-size: 11px;
  color: rgba(167, 182, 206, 0.85);
}

.rt-user-card__arrow {
  margin-left: auto;
  font-size: 12px;
}
</style>
