<script setup lang="ts">
/**
 * 顶部操作栏：导航折叠、面包屑、语言切换、通知、用户菜单。
 * 视觉：磨砂玻璃吸顶条 —— 半透明 + 重模糊，让画布光晕透上来，
 * 实底会把页面从中间切开，破坏"一整块连续表面"的观感。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  Bell,
  CircleCheck,
  CircleClose,
  Expand,
  Fold,
  InfoFilled,
  SwitchButton,
  User,
  Warning
} from '@element-plus/icons-vue'
import { setLocale, useI18n, type AppLocale } from '@/i18n'
import { useUserStore } from '@/stores/user'
import { useNotificationStore } from '@/stores/notification'
import {
  formatRelativeTime,
  notificationBody,
  notificationRoute,
  notificationTitle,
  notificationTone
} from '@/utils/notificationText'
import type { AppNotification } from '@/api/notification'

defineProps<{ collapsed: boolean }>()
const emit = defineEmits<{ toggle: [] }>()

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const notificationStore = useNotificationStore()
const { t, locale } = useI18n()

/** 下拉面板显隐：跳转时要主动关闭，否则浮层会盖在目标页面上 */
const notifyVisible = ref(false)

const LEVEL_ICON = {
  success: CircleCheck,
  warning: Warning,
  error: CircleClose,
  info: InfoFilled
} as const

function iconOf(level: string) {
  return LEVEL_ICON[level as keyof typeof LEVEL_ICON] || InfoFilled
}

onMounted(() => {
  if (userStore.isLoggedIn) notificationStore.startPolling()
})

onBeforeUnmount(() => {
  notificationStore.stopPolling()
})

/** 点通知：先标记已读，再按后端给的语义动作跳转 */
async function openNotification(item: AppNotification) {
  notifyVisible.value = false
  await notificationStore.markRead(item.id)
  const target = notificationRoute(item)
  if (target) router.push(target)
}

async function handleMarkAllRead() {
  if (!notificationStore.hasUnread) return
  const updated = await notificationStore.markAllRead()
  if (updated > 0) ElMessage.success(t('notify.markedAll'))
}

async function handleRemoveNotification(item: AppNotification) {
  await notificationStore.remove(item.id)
}

function goNotificationCenter() {
  notifyVisible.value = false
  router.push('/notifications')
}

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
    // 清空通知，避免下一个账号登录时闪出上一个账号的消息
    notificationStore.reset()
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

      <el-popover
        v-model:visible="notifyVisible"
        placement="bottom-end"
        :width="360"
        trigger="click"
        popper-class="rt-notify-popover"
        @show="notificationStore.refreshPreview()"
      >
        <template #reference>
          <button
            type="button"
            class="rt-icon-btn rt-bell"
            :aria-label="t('notify.title')"
            :title="t('notify.title')"
          >
            <el-icon><Bell /></el-icon>
            <span v-if="notificationStore.hasUnread" class="rt-bell__badge">
              {{ notificationStore.badgeText }}
            </span>
          </button>
        </template>

        <div class="rt-notify">
          <header class="rt-notify__head">
            <span class="rt-notify__title">{{ t('notify.title') }}</span>
            <button
              type="button"
              class="rt-notify__link"
              :disabled="!notificationStore.hasUnread"
              @click="handleMarkAllRead"
            >
              {{ t('notify.markAllRead') }}
            </button>
          </header>

          <div v-if="!notificationStore.items.length" class="rt-notify__empty">
            <el-icon><Bell /></el-icon>
            <p>{{ t('notify.empty') }}</p>
            <span>{{ t('notify.emptyHint') }}</span>
          </div>

          <ul v-else class="rt-notify__list">
            <li
              v-for="item in notificationStore.items"
              :key="item.id"
              class="rt-notify__item"
              :class="{ 'is-unread': !item.is_read }"
              @click="openNotification(item)"
            >
              <span
                class="rt-notify__mark"
                :style="{
                  color: notificationTone(item.level).color,
                  background: notificationTone(item.level).bg
                }"
              >
                <el-icon><component :is="iconOf(item.level)" /></el-icon>
              </span>
              <div class="rt-notify__content">
                <p class="rt-notify__item-title">{{ notificationTitle(item) }}</p>
                <p class="rt-notify__item-text">{{ notificationBody(item) }}</p>
                <span class="rt-notify__time">{{ formatRelativeTime(item.created_at) }}</span>
              </div>
              <button
                type="button"
                class="rt-notify__remove"
                :aria-label="t('notify.delete')"
                @click.stop="handleRemoveNotification(item)"
              >
                ×
              </button>
            </li>
          </ul>

          <footer class="rt-notify__foot">
            <button type="button" class="rt-notify__link" @click="goNotificationCenter">
              {{ t('notify.viewAll') }}
            </button>
          </footer>
        </div>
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

/* ---- 铃铛与未读徽标 ---- */
.rt-bell {
  position: relative;
}

.rt-bell__badge {
  position: absolute;
  top: 1px;
  right: 0;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: var(--rt-radius-pill);
  background: var(--rt-danger);
  color: #1a0509;
  font-size: 10px;
  font-weight: 700;
  line-height: 16px;
  text-align: center;
  font-variant-numeric: tabular-nums;
  box-shadow: 0 0 0 2px rgba(7, 11, 20, 0.9);
}

/* ---- 通知下拉面板 ---- */
.rt-notify {
  margin: -4px;
}

.rt-notify__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px 10px;
  border-bottom: 1px solid var(--rt-divider);
}

.rt-notify__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.rt-notify__link {
  border: none;
  background: none;
  padding: 0;
  font-family: inherit;
  font-size: 12px;
  color: var(--rt-primary-light);
  cursor: pointer;
  transition: color var(--rt-transition);
}

.rt-notify__link:hover:not(:disabled) {
  color: var(--rt-accent);
}

.rt-notify__link:disabled {
  color: var(--rt-text-3);
  cursor: not-allowed;
}

.rt-notify__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 30px 16px;
  color: var(--rt-text-3);
}

.rt-notify__empty .el-icon {
  font-size: 22px;
  color: var(--rt-text-3);
  opacity: 0.7;
}

.rt-notify__empty p {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text-2);
}

.rt-notify__empty span {
  font-size: 11.5px;
}

.rt-notify__list {
  max-height: 340px;
  overflow-y: auto;
  margin: 0;
  padding: 4px 0;
  list-style: none;
}

.rt-notify__item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 10px 10px 12px;
  cursor: pointer;
  border-left: 2px solid transparent;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.rt-notify__item:hover {
  background: var(--rt-surface-hover);
}

/* 未读用左侧亮条 + 更亮的标题，不靠加粗堆砌 */
.rt-notify__item.is-unread {
  border-left-color: var(--rt-primary-light);
  background: rgba(59, 130, 246, 0.06);
}

.rt-notify__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: var(--rt-radius-sm);
  flex-shrink: 0;
  font-size: 14px;
}

.rt-notify__content {
  flex: 1;
  min-width: 0;
}

.rt-notify__item-title {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--rt-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rt-notify__item-text {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--rt-text-2);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.rt-notify__time {
  display: block;
  margin-top: 5px;
  font-family: var(--rt-font-mono);
  font-size: 11px;
  color: var(--rt-text-3);
}

.rt-notify__remove {
  border: none;
  background: none;
  padding: 0 2px;
  font-size: 15px;
  line-height: 1;
  color: var(--rt-text-3);
  cursor: pointer;
  opacity: 0;
  transition: opacity var(--rt-transition), color var(--rt-transition);
}

.rt-notify__item:hover .rt-notify__remove {
  opacity: 1;
}

.rt-notify__remove:hover {
  color: var(--rt-danger);
}

.rt-notify__foot {
  display: flex;
  justify-content: center;
  padding: 8px 10px 4px;
  border-top: 1px solid var(--rt-divider);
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
