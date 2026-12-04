<script setup lang="ts">
/**
 * 顶部操作栏：导航折叠、面包屑、语言切换、通知、用户菜单。
 * 视觉：磨砂玻璃吸顶条 —— 半透明 + 重模糊，让画布光晕透上来，
 * 实底会把页面从中间切开，破坏"一整块连续表面"的观感。
 */
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowDown, Bell, Expand, Fold, SwitchButton, User } from '@element-plus/icons-vue'
import { setLocale, useI18n, type AppLocale } from '@/i18n'
import { useUserStore } from '@/stores/user'

defineProps<{ collapsed: boolean }>()
const emit = defineEmits<{ toggle: [] }>()

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { t, locale } = useI18n()

const breadcrumbs = computed(() => {
  const keys = route.meta.breadcrumbKeys
  if (Array.isArray(keys) && keys.length > 0) {
    return keys.map((key) => t(key))
  }
  const titleKey = route.meta.titleKey
  return titleKey ? [t('app.name'), t(titleKey)] : [t('app.name')]
})

const displayName = computed(() => {
  if (userStore.isGuest) return t('top.guestName')
  return userStore.user?.nickname || userStore.user?.username || ''
})
const avatarUrl = computed(() => userStore.user?.avatar_url || '')
const initial = computed(() => (displayName.value || '?').charAt(0).toUpperCase())

function switchLocale(next: AppLocale) {
  if (next === locale.value) return
  setLocale(next)
}

async function handleUserCommand(command: string) {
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
  <header class="rt-topbar">
    <div class="rt-topbar__left">
      <button
        type="button"
        class="rt-icon-btn"
        :aria-label="collapsed ? t('top.expand') : t('top.collapse')"
        :title="collapsed ? t('top.expand') : t('top.collapse')"
        @click="emit('toggle')"
      >
        <el-icon><Expand v-if="collapsed" /><Fold v-else /></el-icon>
      </button>

      <nav class="rt-topbar__crumbs" aria-label="Breadcrumb">
        <template v-for="(crumb, index) in breadcrumbs" :key="`${crumb}-${index}`">
          <span v-if="index > 0" class="rt-topbar__crumb-sep">/</span>
          <span
            class="rt-topbar__crumb"
            :class="{ 'is-current': index === breadcrumbs.length - 1 }"
          >
            {{ crumb }}
          </span>
        </template>
      </nav>
    </div>

    <div class="rt-topbar__right">
      <el-dropdown trigger="click" @command="switchLocale">
        <button type="button" class="rt-lang-btn" :title="t('top.language')">
          {{ locale === 'en-US' ? 'EN' : '中' }}
          <el-icon class="rt-lang-btn__arrow"><ArrowDown /></el-icon>
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="zh-CN" :class="{ 'is-active': locale === 'zh-CN' }">
              简体中文
            </el-dropdown-item>
            <el-dropdown-item command="en-US" :class="{ 'is-active': locale === 'en-US' }">
              English
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-popover placement="bottom-end" :width="240" trigger="click">
        <template #reference>
          <button type="button" class="rt-icon-btn" :aria-label="t('top.notifications')">
            <el-icon><Bell /></el-icon>
          </button>
        </template>
        <p class="rt-popover__title">{{ t('top.notifications') }}</p>
        <p class="rt-popover__text">{{ t('top.notificationsPending') }}</p>
      </el-popover>

      <span class="rt-topbar__divider" aria-hidden="true"></span>

      <el-dropdown trigger="click" @command="handleUserCommand">
        <button type="button" class="rt-user">
          <span class="rt-user__avatar">
            <img v-if="avatarUrl" :src="avatarUrl" alt="" />
            <span v-else>{{ initial }}</span>
          </span>
          <span class="rt-user__name">{{ displayName }}</span>
          <el-icon class="rt-user__arrow"><ArrowDown /></el-icon>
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
  </header>
</template>

<style scoped>
/* 磨砂条：半透明填充 + 重模糊，让画布光晕从下面透上来 */
.rt-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: var(--rt-header-height);
  padding: 0 20px;
  background: rgba(7, 11, 20, 0.72);
  -webkit-backdrop-filter: blur(20px) saturate(170%);
  backdrop-filter: blur(20px) saturate(170%);
  border-bottom: 1px solid var(--rt-border);
  flex-shrink: 0;
  position: sticky;
  top: 0;
  z-index: 20;
}

.rt-topbar__left,
.rt-topbar__right {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.rt-topbar__crumbs {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 13px;
  color: var(--rt-text-3);
  overflow: hidden;
  white-space: nowrap;
}

.rt-topbar__crumb.is-current {
  color: var(--rt-text);
  font-weight: 600;
}

.rt-topbar__crumb-sep {
  color: rgba(120, 170, 255, 0.28);
}

.rt-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: 1px solid transparent;
  border-radius: var(--rt-radius-sm);
  background: transparent;
  color: var(--rt-text-2);
  cursor: pointer;
  font-size: 16px;
  transition: background var(--rt-transition), color var(--rt-transition),
    border-color var(--rt-transition);
}

.rt-icon-btn:hover {
  background: var(--rt-glass);
  border-color: var(--rt-border);
  color: var(--rt-text);
}

.rt-lang-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-sm);
  background: var(--rt-glass);
  color: var(--rt-text-2);
  font-size: 12px;
  font-family: inherit;
  cursor: pointer;
  transition: border-color var(--rt-transition), color var(--rt-transition);
}

.rt-lang-btn:hover {
  border-color: var(--rt-primary-border);
  color: var(--rt-primary-light);
}

.rt-lang-btn__arrow {
  font-size: 11px;
}

.rt-topbar__divider {
  width: 1px;
  height: 18px;
  background: var(--rt-border);
}

.rt-user {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 8px 0 4px;
  border: 1px solid transparent;
  border-radius: var(--rt-radius-pill);
  background: transparent;
  font-family: inherit;
  color: var(--rt-text);
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.rt-user:hover {
  background: var(--rt-glass);
  border-color: var(--rt-border);
}

.rt-user__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--rt-primary-soft);
  border: 1px solid var(--rt-primary-border);
  color: var(--rt-primary-light);
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  flex-shrink: 0;
}

.rt-user__avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.rt-user__name {
  max-width: 120px;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-user__arrow {
  font-size: 11px;
  color: var(--rt-text-3);
}

.rt-popover__title {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.rt-popover__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-2);
}

@media (max-width: 900px) {
  .rt-topbar {
    padding: 0 12px;
  }

  .rt-user__name,
  .rt-topbar__crumbs {
    display: none;
  }
}
</style>
