<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>个人信息设置</h2>
      <p class="page-desc">编辑您的个人信息。修改后请点击"保存"按钮确认，未保存的修改不会影响下次登录回显。</p>
    </div>

    <div class="profile-container">
      <!-- 草稿状态提示 -->
      <el-alert
        v-if="draftStore.hasDraft"
        title="您有未保存的修改"
        type="warning"
        :closable="false"
        show-icon
        class="draft-alert"
      >
        <template #default>
          <span>您有未保存的草稿修改，请点击"保存修改"持久化，或点击"取消"丢弃修改。</span>
        </template>
      </el-alert>

      <el-card shadow="never" class="profile-card">
        <template #header>
          <div class="card-header">
            <span>基本信息</span>
            <el-tag v-if="draftStore.isModified" type="warning" size="small">已修改</el-tag>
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
          <el-form-item label="用户ID">
            <el-input :model-value="userStore.user?.user_id || ''" disabled />
          </el-form-item>
          <el-form-item label="用户名">
            <el-input :model-value="userStore.user?.username || ''" disabled />
          </el-form-item>
          <el-form-item label="角色">
            <el-input :model-value="userStore.user?.role || ''" disabled />
          </el-form-item>

          <el-divider content-position="left">可编辑信息</el-divider>

          <!-- 可编辑字段 -->
          <el-form-item label="昵称">
            <el-input
              :model-value="draftStore.draftData.nickname"
              @update:model-value="(v: string) => draftStore.updateField('nickname', v)"
              placeholder="请输入昵称"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item label="真实姓名">
            <el-input
              :model-value="draftStore.draftData.real_name"
              @update:model-value="(v: string) => draftStore.updateField('real_name', v)"
              placeholder="请输入真实姓名"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item label="部门">
            <el-input
              :model-value="draftStore.draftData.department"
              @update:model-value="(v: string) => draftStore.updateField('department', v)"
              placeholder="请输入部门"
              maxlength="100"
              clearable
            />
          </el-form-item>
          <el-form-item label="邮箱">
            <el-input
              :model-value="draftStore.draftData.email"
              @update:model-value="(v: string) => draftStore.updateField('email', v)"
              placeholder="请输入邮箱"
              maxlength="255"
              clearable
            />
          </el-form-item>
          <el-form-item label="手机号">
            <el-input
              :model-value="draftStore.draftData.phone"
              @update:model-value="(v: string) => draftStore.updateField('phone', v)"
              placeholder="请输入手机号"
              maxlength="20"
              clearable
            />
          </el-form-item>
          <el-form-item label="个人简介">
            <el-input
              :model-value="draftStore.draftData.bio"
              @update:model-value="(v: string) => draftStore.updateField('bio', v)"
              type="textarea"
              :rows="4"
              placeholder="请输入个人简介"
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
                <el-icon><Check /></el-icon> 保存修改
              </el-button>
              <el-button
                :disabled="!draftStore.isModified"
                @click="handleCancel"
              >
                <el-icon><Close /></el-icon> 取消
              </el-button>
            </div>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 修改密码 -->
      <el-card shadow="never" class="profile-card">
        <template #header>
          <span>修改密码</span>
        </template>
        <el-form
          ref="passwordFormRef"
          :model="passwordForm"
          label-width="100px"
          label-position="right"
          :rules="passwordRules"
        >
          <el-form-item label="旧密码" prop="old_password">
            <el-input
              v-model="passwordForm.old_password"
              type="password"
              placeholder="请输入旧密码"
              show-password
            />
          </el-form-item>
          <el-form-item label="新密码" prop="new_password">
            <el-input
              v-model="passwordForm.new_password"
              type="password"
              placeholder="请输入新密码（8-20位，含大小写字母和数字）"
              show-password
            />
          </el-form-item>
          <el-form-item label="确认密码" prop="confirm_password">
            <el-input
              v-model="passwordForm.confirm_password"
              type="password"
              placeholder="请再次输入新密码"
              show-password
            />
          </el-form-item>
          <el-form-item>
            <el-button type="warning" :loading="changingPassword" @click="handleChangePassword">
              修改密码
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { Check, Close } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { useUserDraftStore } from '@/stores/userDraftStore'
import { authApi } from '@/api/auth'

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
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const passwordRules: FormRules = {
  old_password: [{ required: true, message: '请输入旧密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, max: 20, message: '密码长度8-20位', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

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
    '确定要放弃所有未保存的修改吗？修改将恢复为上次保存的状态。',
    '确认取消',
    { confirmButtonText: '确定放弃', cancelButtonText: '继续编辑', type: 'warning' }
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
      ElMessage.success('密码修改成功，请重新登录')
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
    const msg = err?.response?.data?.detail || '密码修改失败'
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
  color: #303133;
}

.page-desc {
  margin: 0;
  color: #909399;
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