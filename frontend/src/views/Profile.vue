<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>{{ t('profile.title') }}</h2>
      <p class="page-desc">{{ t('profile.desc') }}</p>
    </div>

    <div class="profile-container">
      <!-- 草稿状态提示 -->
      <el-alert
        v-if="draftStore.hasDraft"
        :title="t('profile.draftTitle')"
        type="warning"
        :closable="false"
        show-icon
        class="draft-alert"
      >
        <template #default>
          <span>{{ t('profile.draftDesc') }}</span>
        </template>
      </el-alert>

      <el-card shadow="never" class="profile-card">
        <template #header>
          <div class="card-header">
            <span>{{ t('cases.basicInfo') }}</span>
            <el-tag v-if="draftStore.isModified" type="warning" size="small">{{ t('profile.modified') }}</el-tag>
          </div>
        </template>

        <el-form
          ref="formRef"
          :model="draftStore.draftData"
          label-width="100px"
          label-position="right"
          class="profile-form"
        >
          <!-- 只读字段 -->
          <el-form-item :label="t('profile.userId')">
            <el-input :model-value="userStore.user?.user_id || ''" disabled />
          </el-form-item>
          <el-form-item :label="t('settings.username')">
            <el-input :model-value="userStore.user?.username || ''" disabled />
          </el-form-item>
          <el-form-item :label="t('profile.role')">
            <el-input :model-value="userStore.user?.role || ''" disabled />
          </el-form-item>

          <el-divider content-position="left">{{ t('profile.editableInfo') }}</el-divider>

          <!-- 可编辑字段 -->
          <el-form-item :label="t('profile.nickname')">
            <el-input
              :model-value="draftStore.draftData.nickname"
              @update:model-value="(v: string) => draftStore.updateField('nickname', v)"
              :placeholder="t('profile.nicknamePlaceholder')"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item :label="t('profile.realName')">
            <el-input
              :model-value="draftStore.draftData.real_name"
              @update:model-value="(v: string) => draftStore.updateField('real_name', v)"
              :placeholder="t('profile.realNamePlaceholder')"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item :label="t('profile.department')">
            <el-input
              :model-value="draftStore.draftData.department"
              @update:model-value="(v: string) => draftStore.updateField('department', v)"
              :placeholder="t('profile.departmentPlaceholder')"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item :label="t('settings.email')">
            <el-input
              :model-value="draftStore.draftData.email"
              @update:model-value="(v: string) => draftStore.updateField('email', v)"
              :placeholder="t('login.emailPlaceholder')"
              maxlength="255"
              clearable
            />
          </el-form-item>
          <el-form-item :label="t('profile.phone')">
            <el-input
              :model-value="draftStore.draftData.phone"
              @update:model-value="(v: string) => draftStore.updateField('phone', v)"
              :placeholder="t('login.phonePlaceholder')"
              maxlength="20"
              clearable
            />
          </el-form-item>
          <el-form-item :label="t('profile.bio')">
            <el-input
              :model-value="draftStore.draftData.bio"
              @update:model-value="(v: string) => draftStore.updateField('bio', v)"
              type="textarea"
              :rows="4"
              :placeholder="t('profile.bioPlaceholder')"
              maxlength="500"
              show-word-limit
            />
          </el-form-item>

          <!-- 操作按钮 -->
          <el-form-item>
            <div class="form-actions">
              <el-button
                type="primary"
                :loading="draftStore.isCommitting"
                :disabled="!draftStore.isModified"
                @click="handleSave"
              >
                <el-icon><Check /></el-icon> {{ t('profile.saveChanges') }}
              </el-button>
              <el-button
                :disabled="!draftStore.isModified"
                @click="handleCancel"
              >
                <el-icon><Close /></el-icon> {{ t('common.cancel') }}
              </el-button>
            </div>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 修改密码 -->
      <el-card shadow="never" class="profile-card">
        <template #header>
          <span>{{ t('settings.changePassword') }}</span>
        </template>
        <el-form
          ref="passwordFormRef"
          :model="passwordForm"
          label-width="100px"
          label-position="right"
          :rules="passwordRules"
        >
          <el-form-item :label="t('profile.oldPassword')" prop="old_password">
            <el-input
              v-model="passwordForm.old_password"
              type="password"
              :placeholder="t('profile.oldPasswordPlaceholder')"
              show-password
            />
          </el-form-item>
          <el-form-item :label="t('settings.newPassword')" prop="new_password">
            <el-input
              v-model="passwordForm.new_password"
              type="password"
              :placeholder="t('profile.newPasswordPlaceholder')"
              show-password
            />
          </el-form-item>
          <el-form-item :label="t('profile.confirmPassword')" prop="confirm_password">
            <el-input
              v-model="passwordForm.confirm_password"
              type="password"
              :placeholder="t('profile.confirmPasswordPlaceholder')"
              show-password
            />
          </el-form-item>
          <el-form-item>
            <el-button type="warning" :loading="changingPassword" @click="handleChangePassword">
              {{ t('settings.changePassword') }}
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { Check, Close } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { useUserDraftStore } from '@/stores/userDraftStore'
import { authApi } from '@/api/auth'
import { useI18n } from '@/i18n'

const { t } = useI18n()

const userStore = useUserStore()
const draftStore = useUserDraftStore()

const formRef = ref<FormInstance>()
const passwordFormRef = ref<FormInstance>()

// 密码修改
const changingPassword = ref(false)
const passwordForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const validateConfirmPassword = (_rule: any, value: string, callback: any) => {
  if (value !== passwordForm.new_password) {
    callback(new Error(t('login.passwordMismatch')))
  } else {
    callback()
  }
}

const passwordRules = computed<FormRules>(() => ({
  old_password: [{ required: true, message: t('profile.oldPasswordPlaceholder'), trigger: 'blur' }],
  new_password: [
    { required: true, message: t('profile.newPasswordRequired'), trigger: 'blur' },
    { min: 8, max: 20, message: t('profile.passwordLength'), trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: t('profile.confirmRequired'), trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}))

onMounted(async () => {
  draftStore.initFromUser()
  await draftStore.loadDraft()
})

async function handleSave() {
  const success = await draftStore.commitDraft()
  if (success) {
    // 刷新用户信息
    await userStore.fetchCurrentUser()
  }
}

async function handleCancel() {
  await ElMessageBox.confirm(
    t('profile.discardConfirm'),
    t('profile.discardTitle'),
    {
      confirmButtonText: t('profile.discardOk'),
      cancelButtonText: t('profile.discardCancel'),
      type: 'warning'
    }
  )
  await draftStore.discardDraft()
}

async function handleChangePassword() {
  if (!passwordFormRef.value) return
  const valid = await passwordFormRef.value.validate().catch(() => false)
  if (!valid) return

  changingPassword.value = true
  try {
    const res = await authApi.changePassword({
      old_password: passwordForm.old_password,
      new_password: passwordForm.new_password
    })
    if (res.success) {
      ElMessage.success(t('profile.passwordChanged'))
      passwordForm.old_password = ''
      passwordForm.new_password = ''
      passwordForm.confirm_password = ''
      // 可选：自动登出
      setTimeout(() => {
        userStore.logout()
        window.location.href = '/login'
      }, 1500)
    }
  } catch (err: any) {
    const msg = err?.response?.data?.detail || t('profile.passwordChangeFailed')
    ElMessage.error(msg)
  } finally {
    changingPassword.value = false
  }
}
</script>

<style scoped>
.profile-page {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  font-size: 20px;
  color: var(--rt-text);
}

.page-desc {
  margin: 0;
  color: var(--rt-text-3);
  font-size: 14px;
}

.profile-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.draft-alert {
  margin-bottom: 0;
}

.profile-card {
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.profile-form {
  max-width: 500px;
}

.form-actions {
  display: flex;
  gap: 12px;
}
</style>