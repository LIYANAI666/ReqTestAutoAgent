<script setup lang="ts">
/**
 * 系统设置
 * 仅包含当前系统真实支持的能力：个人资料、修改密码、语言切换、系统状态
 * 主题深色与系统级配置未实现，明确标注为规划中/无权限，不做假开关
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Key, Monitor, Setting, User } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { authApi } from '@/api/auth'
import { getHealth, type HealthResponse } from '@/api/system'
import { useUserStore } from '@/stores/user'
import { locale, setLocale, type AppLocale } from '@/i18n'
import { t } from '@/i18n'

const router = useRouter()
const userStore = useUserStore()

const profileSaving = ref(false)
const passwordSaving = ref(false)
const healthLoading = ref(false)
const healthError = ref('')
const health = ref<HealthResponse | null>(null)

const profileForm = reactive({ email: '' })
const passwordForm = reactive({ oldPassword: '', newPassword: '', confirmPassword: '' })

const username = computed(() => userStore.user?.username || '-')
const userId = computed(() => userStore.user?.user_id || '-')

const currentLocale = computed<AppLocale>({
  get: () => locale.value,
  set: (value) => setLocale(value)
})

/** 把后端健康检查的英文状态映射为界面语言 */
function healthLabel(raw: string): string {
  const value = (raw || '').toLowerCase()
  if (value === 'ok' || value === 'healthy') return t('health.healthy')
  if (value === 'degraded') return t('health.degraded')
  if (value.startsWith('unhealthy')) return t('health.unhealthy')
  return raw || '-'
}

const healthTone = computed(() => {
  const value = (health.value?.status || '').toLowerCase()
  if (value === 'ok' || value === 'healthy') return 'success'
  return 'warning'
})

function resolveError(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detail) return detail
  const message = (error as { message?: string })?.message
  return message || fallback
}

async function saveProfile() {
  profileSaving.value = true
  try {
    await authApi.updateProfile({ email: profileForm.email.trim() })
    await userStore.fetchCurrentUser()
    ElMessage.success(t('settings.profileSaved'))
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    profileSaving.value = false
  }
}

async function changePassword() {
  if (!passwordForm.oldPassword || !passwordForm.newPassword || !passwordForm.confirmPassword) {
    ElMessage.warning(t('settings.passwordRequired'))
    return
  }
  if (passwordForm.newPassword.length < 6) {
    ElMessage.warning(t('settings.passwordMin'))
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirmPassword) {
    ElMessage.warning(t('settings.passwordMismatch'))
    return
  }
  passwordSaving.value = true
  try {
    await authApi.changePassword({
      old_password: passwordForm.oldPassword,
      new_password: passwordForm.newPassword
    })
    passwordForm.oldPassword = ''
    passwordForm.newPassword = ''
    passwordForm.confirmPassword = ''
    ElMessage.success(t('settings.passwordChanged'))
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    passwordSaving.value = false
  }
}

async function loadHealth() {
  healthLoading.value = true
  healthError.value = ''
  try {
    health.value = await getHealth()
  } catch (error) {
    healthError.value = resolveError(error, t('settings.healthFailed'))
  } finally {
    healthLoading.value = false
  }
}

onMounted(async () => {
  if (!userStore.user) {
    try {
      await userStore.fetchCurrentUser()
    } catch {
      // 用户信息加载失败时保持占位符，不阻断页面
    }
  }
  profileForm.email = userStore.user?.email || ''
  await loadHealth()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.settings')" :description="t('settings.desc')" />

    <div class="settings-grid">
      <AppCard :title="t('settings.profile')">
        <template #extra>
          <el-icon class="section-icon"><User /></el-icon>
        </template>
        <el-form label-position="top" class="settings-form">
          <el-form-item :label="t('settings.username')">
            <el-input :model-value="username" disabled />
          </el-form-item>
          <el-form-item :label="t('settings.userId')">
            <el-input :model-value="userId" disabled />
          </el-form-item>
          <el-form-item :label="t('settings.email')">
            <el-input v-model="profileForm.email" placeholder="name@example.com" />
          </el-form-item>
          <el-button type="primary" :loading="profileSaving" @click="saveProfile">
            {{ t('settings.saveProfile') }}
          </el-button>
        </el-form>
      </AppCard>

      <AppCard :title="t('settings.security')">
        <template #extra>
          <el-icon class="section-icon"><Key /></el-icon>
        </template>
        <el-form label-position="top" class="settings-form">
          <el-form-item :label="t('settings.oldPassword')">
            <el-input v-model="passwordForm.oldPassword" type="password" show-password autocomplete="current-password" />
          </el-form-item>
          <el-form-item :label="t('settings.newPassword')">
            <el-input v-model="passwordForm.newPassword" type="password" show-password autocomplete="new-password" />
          </el-form-item>
          <el-form-item :label="t('settings.confirmPassword')">
            <el-input v-model="passwordForm.confirmPassword" type="password" show-password autocomplete="new-password" />
          </el-form-item>
          <el-button :loading="passwordSaving" @click="changePassword">
            {{ t('settings.changePassword') }}
          </el-button>
        </el-form>
      </AppCard>

      <AppCard :title="t('settings.preferences')">
        <template #extra>
          <el-icon class="section-icon"><Setting /></el-icon>
        </template>
        <div class="pref-row">
          <span class="pref-label">{{ t('settings.language') }}</span>
          <el-radio-group v-model="currentLocale">
            <el-radio-button value="zh-CN">简体中文</el-radio-button>
            <el-radio-button value="en-US">English</el-radio-button>
          </el-radio-group>
        </div>
        <div class="pref-row">
          <span class="pref-label">{{ t('settings.theme') }}</span>
          <div class="theme-options">
            <el-radio-group model-value="light">
              <el-radio-button value="light">{{ t('settings.themeLight') }}</el-radio-button>
              <el-radio-button value="dark" disabled>
                {{ t('settings.themeDark') }}
              </el-radio-button>
            </el-radio-group>
            <el-tag size="small" type="info" effect="plain">{{ t('models.planned') }}</el-tag>
          </div>
        </div>
        <p class="pref-hint">{{ t('settings.languageHint') }}</p>
      </AppCard>

      <AppCard :title="t('settings.system')">
        <template #extra>
          <el-icon class="section-icon"><Monitor /></el-icon>
        </template>

        <div v-if="healthLoading" class="system-loading">{{ t('common.loading') }}</div>
        <div v-else-if="healthError" class="system-error">
          <p>{{ healthError }}</p>
          <el-button size="small" @click="loadHealth">{{ t('settings.reload') }}</el-button>
        </div>
        <div v-else-if="health" class="system-rows">
          <div class="system-row">
            <span>{{ t('settings.status') }}</span>
            <el-tag :type="healthTone" effect="light">
              {{ healthLabel(health.status) }}
            </el-tag>
          </div>
          <div class="system-row">
            <span>{{ t('settings.version') }}</span>
            <span class="system-value">{{ health.version }}</span>
          </div>
          <div class="system-row">
            <span>{{ t('settings.database') }}</span>
            <span class="system-value" :title="health.database">{{ healthLabel(health.database) }}</span>
          </div>
          <div class="system-row">
            <span>{{ t('settings.cache') }}</span>
            <span class="system-value" :title="health.cache">{{ healthLabel(health.cache) }}</span>
          </div>
          <div class="system-row">
            <span>{{ t('settings.apiPrefix') }}</span>
            <span class="system-value system-value--mono">/api/v1</span>
          </div>
        </div>

        <div class="system-footer">
          <p class="pref-hint">{{ t('settings.permissionNote') }}</p>
          <el-button link type="primary" @click="router.push('/models')">
            {{ t('settings.openModels') }}
          </el-button>
        </div>
      </AppCard>
    </div>
  </div>
</template>

<style scoped>
.settings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.section-icon {
  color: var(--rt-text-3);
}

.settings-form {
  max-width: 420px;
}

.pref-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 8px 0 14px;
  border-bottom: 1px solid var(--rt-border-soft);
}

.pref-row + .pref-row {
  border-bottom: none;
  padding-top: 14px;
}

.pref-label {
  font-size: 13px;
  color: var(--rt-text);
}

.theme-options {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pref-hint {
  margin: 6px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

.system-rows {
  display: flex;
  flex-direction: column;
}

.system-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 8px 0;
  border-bottom: 1px solid var(--rt-border-soft);
  font-size: 12.5px;
  color: var(--rt-text-2);
}

.system-row:last-child {
  border-bottom: none;
}

.system-value {
  color: var(--rt-text);
}

.system-value--mono {
  font-family: var(--rt-font-mono);
  font-size: 12px;
}

.system-loading {
  padding: 16px 0;
  font-size: 12.5px;
  color: var(--rt-text-3);
}

.system-error {
  padding: 8px 0;
  font-size: 12.5px;
  color: var(--rt-danger);
}

.system-error p {
  margin: 0 0 8px;
}

.system-footer {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--rt-border-soft);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

@media (max-width: 1100px) {
  .settings-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .pref-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
}
</style>
