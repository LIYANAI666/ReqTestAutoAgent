<script setup lang="ts">
/**
 * 通知中心整页
 *
 * 与顶栏下拉的分工：下拉只看最近 8 条、用于快速扫一眼；
 * 这里做完整管理——筛选未读、翻页、批量已读、清空已读。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Bell,
  CircleCheck,
  CircleClose,
  Delete,
  InfoFilled,
  Warning
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useI18n } from '@/i18n'
import { useNotificationStore } from '@/stores/notification'
import {
  formatRelativeTime,
  notificationBody,
  notificationRoute,
  notificationTitle,
  notificationTone
} from '@/utils/notificationText'
import type { AppNotification } from '@/api/notification'

const router = useRouter()
const { t } = useI18n()
const store = useNotificationStore()

const LEVEL_ICON = {
  success: CircleCheck,
  warning: Warning,
  error: CircleClose,
  info: InfoFilled
} as const

function iconOf(level: string) {
  return LEVEL_ICON[level as keyof typeof LEVEL_ICON] || InfoFilled
}

const tab = ref<'all' | 'unread'>('all')
const page = ref(1)
const pageSize = 20
const total = ref(0)
/** 整页自己持有列表：store.items 是给铃铛下拉的 8 条预览，两者不能混用 */
const items = ref<AppNotification[]>([])

const isEmpty = computed(() => !store.loading && items.value.length === 0)

async function load() {
  try {
    const data = await store.fetchPage({
      only_unread: tab.value === 'unread',
      limit: pageSize,
      offset: (page.value - 1) * pageSize
    })
    items.value = data.items
    total.value = data.total
  } catch {
    ElMessage.error(t('notify.loadFailed'))
  }
}

function switchTab(next: 'all' | 'unread') {
  if (tab.value === next) return
  tab.value = next
  page.value = 1
}

function onPageChange(next: number) {
  page.value = next
}

watch([tab, page], () => {
  void load()
})

async function openItem(item: AppNotification) {
  await store.markRead(item.id)
  const target = notificationRoute(item)
  if (target) router.push(target)
}

async function handleMarkAllRead() {
  if (!store.hasUnread) return
  const updated = await store.markAllRead()
  if (updated > 0) ElMessage.success(t('notify.markedAll', { count: updated }))
  await load()
}

async function handleClearRead() {
  try {
    await ElMessageBox.confirm(t('notify.clearConfirm'), t('notify.clearRead'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
  } catch {
    return
  }
  const removed = await store.clearRead()
  ElMessage.success(t('notify.cleared', { count: removed }))
  page.value = 1
  await load()
}

async function handleDelete(item: AppNotification) {
  await store.remove(item.id)
  await load()
}

onMounted(() => {
  // 页面自己维护分页，轮询只更新未读数，避免把用户翻到的页冲掉
  void load()
  void store.fetchUnread()
  store.startPolling()
})

onBeforeUnmount(() => {
  store.stopPolling()
})
</script>

<template>
  <div class="notify-page">
    <header class="notify-page__head">
      <div>
        <h1>{{ t('notify.title') }}</h1>
        <p>{{ t('notify.subtitle') }}</p>
      </div>
      <div class="notify-page__actions">
        <el-button :disabled="!store.hasUnread" size="small" @click="handleMarkAllRead">
          {{ t('notify.markAllRead') }}
        </el-button>
        <el-button size="small" :disabled="!items.length" @click="handleClearRead">
          <el-icon><Delete /></el-icon>
          {{ t('notify.clearRead') }}
        </el-button>
      </div>
    </header>

    <AppCard flush>
      <div class="notify-tabs">
        <button
          type="button"
          class="notify-tab"
          :class="{ 'is-active': tab === 'all' }"
          @click="switchTab('all')"
        >
          {{ t('notify.tabAll') }}
        </button>
        <button
          type="button"
          class="notify-tab"
          :class="{ 'is-active': tab === 'unread' }"
          @click="switchTab('unread')"
        >
          {{ t('notify.tabUnread') }}
          <span v-if="store.unread" class="notify-tab__count">{{ store.badgeText }}</span>
        </button>
      </div>

      <div v-loading="store.loading" class="notify-body">
        <EmptyState
          v-if="isEmpty"
          :title="tab === 'unread' ? t('notify.emptyUnread') : t('notify.empty')"
          :description="t('notify.emptyHint')"
        >
          <template #icon>
            <el-icon><Bell /></el-icon>
          </template>
        </EmptyState>

        <ul v-else class="notify-list">
          <li
            v-for="item in items"
            :key="item.id"
            class="notify-item"
            :class="{ 'is-unread': !item.is_read }"
            @click="openItem(item)"
          >
            <span
              class="notify-item__mark"
              :style="{
                color: notificationTone(item.level).color,
                background: notificationTone(item.level).bg
              }"
            >
              <el-icon><component :is="iconOf(item.level)" /></el-icon>
            </span>
            <div class="notify-item__content">
              <p class="notify-item__title">
                {{ notificationTitle(item) }}
                <span v-if="!item.is_read" class="notify-item__dot" aria-hidden="true"></span>
              </p>
              <p class="notify-item__text">{{ notificationBody(item) }}</p>
              <span class="notify-item__time">
                {{ formatRelativeTime(item.created_at) }}
                <template v-if="item.task_id"> · {{ item.task_id }}</template>
              </span>
            </div>
            <button
              type="button"
              class="notify-item__remove"
              :aria-label="t('notify.delete')"
              @click.stop="handleDelete(item)"
            >
              ×
            </button>
          </li>
        </ul>
      </div>

      <footer v-if="total > pageSize" class="notify-foot">
        <el-pagination
          layout="prev, pager, next"
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          background
          @current-change="onPageChange"
        />
      </footer>
    </AppCard>
  </div>
</template>

<style scoped>
.notify-page {
  padding: 20px;
  max-width: 960px;
  margin: 0 auto;
}

.notify-page__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.notify-page__head h1 {
  margin: 0 0 6px;
  font-size: 22px;
  color: var(--rt-text);
}

.notify-page__head p {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text-2);
}

.notify-page__actions {
  display: flex;
  gap: 8px;
}

.notify-tabs {
  display: flex;
  gap: 4px;
  padding: 10px 14px 0;
  border-bottom: 1px solid var(--rt-divider);
}

.notify-tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px 10px;
  border: none;
  border-bottom: 2px solid transparent;
  background: none;
  font-family: inherit;
  font-size: 13px;
  color: var(--rt-text-3);
  cursor: pointer;
  transition: color var(--rt-transition), border-color var(--rt-transition);
}

.notify-tab:hover {
  color: var(--rt-text-2);
}

.notify-tab.is-active {
  color: var(--rt-text);
  border-bottom-color: var(--rt-primary-light);
  font-weight: 600;
}

.notify-tab__count {
  min-width: 16px;
  padding: 0 4px;
  border-radius: var(--rt-radius-pill);
  background: var(--rt-danger-soft);
  color: var(--rt-danger);
  font-size: 10px;
  font-weight: 700;
  line-height: 15px;
  text-align: center;
}

.notify-body {
  min-height: 220px;
}

.notify-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.notify-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--rt-divider);
  border-left: 2px solid transparent;
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.notify-item:last-child {
  border-bottom: none;
}

.notify-item:hover {
  background: var(--rt-surface-hover);
}

.notify-item.is-unread {
  border-left-color: var(--rt-primary-light);
  background: rgba(59, 130, 246, 0.05);
}

.notify-item__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: var(--rt-radius-sm);
  flex-shrink: 0;
  font-size: 15px;
}

.notify-item__content {
  flex: 1;
  min-width: 0;
}

.notify-item__title {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--rt-text);
}

.notify-item__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--rt-primary-light);
  flex-shrink: 0;
}

.notify-item__text {
  margin: 4px 0 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--rt-text-2);
}

.notify-item__time {
  display: block;
  margin-top: 6px;
  font-family: var(--rt-font-mono);
  font-size: 11px;
  color: var(--rt-text-3);
}

.notify-item__remove {
  border: none;
  background: none;
  padding: 0 2px;
  font-size: 16px;
  line-height: 1;
  color: var(--rt-text-3);
  cursor: pointer;
  opacity: 0;
  transition: opacity var(--rt-transition), color var(--rt-transition);
}

.notify-item:hover .notify-item__remove {
  opacity: 1;
}

.notify-item__remove:hover {
  color: var(--rt-danger);
}

.notify-foot {
  display: flex;
  justify-content: flex-end;
  padding: 12px 16px;
  border-top: 1px solid var(--rt-divider);
}

@media (max-width: 720px) {
  .notify-page {
    padding: 12px;
  }

  .notify-page__head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
