<script setup lang="ts">
/**
 * AI 模型管理
 * - 左侧：提供商目录（含规划中项，不可选）+ 我的配置
 * - 右侧：配置表单，API Key 密码输入且不回显明文
 * - 测试连接：调用后端真实探测，展示状态/响应时间/错误原因/测试时间
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CircleCheck, CircleClose, Connection, Delete, Plus, Star, WarningFilled } from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import {
  llmApi,
  type ProviderCatalogItem,
  type ProviderConfig,
  type ProviderPayload,
  type ProviderTestResult,
  type TaskModelMap
} from '@/api/llm'
import { formatDateTime } from '@/utils/format'
import { TASK_KEYS, buildTaskPayload, collectModelOptions } from '@/utils/taskModels'
import { t } from '@/i18n'

const catalog = ref<ProviderCatalogItem[]>([])
const configs = ref<ProviderConfig[]>([])
const loading = ref(true)
const loadError = ref('')

const selectedId = ref('')
const formMode = ref<'create' | 'edit'>('create')
const saving = ref(false)
const testing = ref(false)
const testResult = ref<ProviderTestResult | null>(null)

const form = reactive({
  name: '',
  provider: 'openai',
  baseUrl: '',
  modelName: '',
  apiKey: '',
  isEnabled: true,
  isDefault: false
})

const selectedConfig = computed(() => configs.value.find((item) => item.config_id === selectedId.value) || null)

/* ===== 任务模型：用户级覆盖，留空回退全局/默认模型 ===== */
const taskLabels: Record<string, string> = {
  analysis: 'models.taskModels.analysis',
  generation: 'models.taskModels.generation',
  vision: 'models.taskModels.vision'
}

const taskModels = reactive<TaskModelMap>({ analysis: '', generation: '', vision: '' })
const effectiveTaskModels = ref<TaskModelMap>({})
const taskModelsLoading = ref(false)
const taskSaving = ref(false)

const modelOptions = computed(() => collectModelOptions(configs.value))

async function loadTaskModels() {
  taskModelsLoading.value = true
  try {
    const res = await llmApi.getTaskModels()
    for (const key of TASK_KEYS) {
      taskModels[key] = res.data.task_models[key] || ''
    }
    effectiveTaskModels.value = res.data.effective || {}
  } catch {
    // 任务模型读取失败不阻断模型配置主流程
  } finally {
    taskModelsLoading.value = false
  }
}

async function saveTaskModels() {
  taskSaving.value = true
  try {
    const res = await llmApi.saveTaskModels(buildTaskPayload(taskModels))
    for (const key of TASK_KEYS) {
      taskModels[key] = res.data.task_models[key] || ''
    }
    ElMessage.success(t('models.taskModels.saved'))
    await loadTaskModels()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    taskSaving.value = false
  }
}

/** 当前选中的提供商是否属于「其他 / 自定义」——需要用户自己填地址与模型名 */
const isCustomProvider = computed(() => {
  const preset = catalog.value.find((item) => item.provider === form.provider)
  return Boolean(preset?.is_custom) || form.provider === 'custom'
})

const verifiedCount = computed(
  () => configs.value.filter((item) => item.config_state === 'verified').length
)
const unverifiedCount = computed(
  () => configs.value.filter((item) => item.config_state !== 'verified').length
)

/**
 * 状态以「真实连通性测试结果」为准，不以「填没填 Key」为准：
 * 随便填一串字符也只是 unverified，必须测试通过才算 verified。
 */
const statusMeta = computed(() => {
  const config = selectedConfig.value
  if (testing.value) {
    return { type: 'testing', label: t('models.state.testing'), latency: null, message: '', testedAt: null }
  }
  if (testResult.value) {
    return {
      type: testResult.value.status === 'success' ? 'verified' : 'failed',
      label:
        testResult.value.status === 'success'
          ? t('models.state.verified')
          : t('models.state.failed'),
      latency: testResult.value.latency_ms,
      message: testResult.value.message,
      testedAt: testResult.value.tested_at
    }
  }
  if (!config) {
    return {
      type: 'incomplete',
      label: t('models.state.incomplete'),
      latency: null,
      message: t('models.state.incompleteHint'),
      testedAt: null
    }
  }
  const state = config.config_state
  if (state === 'incomplete') {
    return {
      type: 'incomplete',
      label: t('models.state.incomplete'),
      latency: null,
      message: t('models.state.missingFields', {
        fields: config.missing_fields.map((field) => t(`models.field.${field}`)).join('、')
      }),
      testedAt: null
    }
  }
  if (state === 'unverified') {
    return {
      type: 'unverified',
      label: t('models.state.unverified'),
      latency: null,
      message: t('models.state.unverifiedHint'),
      testedAt: config.last_tested_at
    }
  }
  return {
    type: state === 'verified' ? 'verified' : 'failed',
    label: state === 'verified' ? t('models.state.verified') : t('models.state.failed'),
    latency: config.last_test_latency_ms,
    message: config.last_test_message || '',
    testedAt: config.last_tested_at
  }
})

function resolveError(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detail) return detail
  const message = (error as { message?: string })?.message
  return message || fallback
}

async function loadAll() {
  loading.value = true
  loadError.value = ''
  try {
    const [catalogRes, listRes] = await Promise.all([llmApi.catalog(), llmApi.list()])
    catalog.value = catalogRes.data.providers
    configs.value = listRes.data.items
    if (!selectedId.value && configs.value.length > 0) {
      selectConfig(configs.value[0])
    }
    await loadTaskModels()
  } catch (error) {
    loadError.value = resolveError(error, t('common.error'))
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.name = ''
  form.provider = 'openai'
  form.baseUrl = ''
  form.modelName = ''
  form.apiKey = ''
  form.isEnabled = true
  form.isDefault = false
  testResult.value = null
}

function startCreate(provider?: ProviderCatalogItem) {
  selectedId.value = ''
  formMode.value = 'create'
  resetForm()
  const target = provider ?? catalog.value.find((item) => item.status === 'available')
  if (target) {
    form.provider = target.provider
    form.baseUrl = target.base_url
    form.modelName = target.default_model
    form.name = target.name
  }
}

function selectConfig(config: ProviderConfig) {
  selectedId.value = config.config_id
  formMode.value = 'edit'
  testResult.value = null
  form.name = config.name
  form.provider = config.provider
  form.baseUrl = config.base_url || ''
  form.modelName = config.model_name || ''
  form.apiKey = ''
  form.isEnabled = config.is_enabled
  form.isDefault = config.is_default
}

function onProviderChange(provider: string) {
  form.provider = provider
  const preset = catalog.value.find((item) => item.provider === provider)
  if (preset && formMode.value === 'create') {
    if (!form.baseUrl) form.baseUrl = preset.base_url
    if (!form.modelName) form.modelName = preset.default_model
  }
}

function validate(): boolean {
  if (!form.name.trim()) {
    ElMessage.warning(t('models.nameRequired'))
    return false
  }
  if (!form.baseUrl.trim()) {
    ElMessage.warning(t('models.baseUrlRequired'))
    return false
  }
  if (!form.modelName.trim()) {
    ElMessage.warning(t('models.modelRequired'))
    return false
  }
  if (formMode.value === 'create' && !form.apiKey.trim()) {
    ElMessage.warning(t('models.keyRequired'))
    return false
  }
  return true
}

async function save() {
  if (!validate()) return
  saving.value = true
  try {
    if (formMode.value === 'create') {
      const response = await llmApi.create({
        name: form.name.trim(),
        provider: form.provider,
        base_url: form.baseUrl.trim(),
        model_name: form.modelName.trim(),
        api_key: form.apiKey.trim(),
        is_enabled: form.isEnabled,
        is_default: form.isDefault
      })
      ElMessage.success(t('models.created'))
      await loadAll()
      selectConfig(response.data.config)
      // 新建即「未验证」：必须明确告诉用户还没验证过，别让人以为已经配好了
      ElMessage.warning(t('models.verifyReminder'))
    } else if (selectedId.value) {
      const payload: Partial<ProviderPayload> = {
        name: form.name.trim(),
        provider: form.provider,
        base_url: form.baseUrl.trim(),
        model_name: form.modelName.trim(),
        is_enabled: form.isEnabled,
        is_default: form.isDefault
      }
      // 空 Key 不提交，避免覆盖已保存密钥
      if (form.apiKey.trim()) payload.api_key = form.apiKey.trim()
      const response = await llmApi.update(selectedId.value, payload)
      ElMessage.success(t('models.updated'))
      form.apiKey = ''
      await loadAll()
      selectConfig(response.data.config)
      // 改了地址/模型/密钥后，后端会把测试结论重置为未验证
      if (response.data.config.config_state !== 'verified') {
        ElMessage.warning(t('models.verifyReminder'))
      }
    }
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    saving.value = false
  }
}

async function runTest() {
  if (!selectedId.value) {
    ElMessage.warning(t('models.needSaveFirst'))
    return
  }
  testing.value = true
  testResult.value = null
  try {
    const response = await llmApi.test(selectedId.value)
    testResult.value = response.data
    if (response.data.status === 'success') {
      ElMessage.success(t('models.status.success'))
    } else {
      // 后端已把失败归类（余额不足/密钥无效/限流），有 hint 时弹明确指引，
      // 不再只给一句「连接测试失败」。
      const detail = response.data as { title?: string; hint?: string }
      if (detail.hint) {
        await ElMessageBox.alert(detail.hint, detail.title || t('models.testFailed'), {
          type: 'error',
          confirmButtonText: t('common.confirm')
        })
      } else {
        ElMessage.error(t('models.testFailed'))
      }
    }
    const current = configs.value.find((item) => item.config_id === selectedId.value)
    if (current) {
      current.last_test_status = response.data.status
      current.last_test_message = response.data.message
      current.last_test_latency_ms = response.data.latency_ms
      current.last_tested_at = response.data.tested_at
      // 同步派生状态，避免左栏标签还停在「未验证」
      current.config_state = response.data.status === 'success' ? 'verified' : 'failed'
      current.is_usable = response.data.status === 'success' && current.is_enabled
    }
  } catch (error) {
    ElMessage.error(resolveError(error, t('models.testFailed')))
  } finally {
    testing.value = false
  }
}

async function setDefault() {
  if (!selectedId.value) return
  try {
    await llmApi.update(selectedId.value, { is_default: true })
    ElMessage.success(t('models.updated'))
    await loadAll()
    const current = configs.value.find((item) => item.config_id === selectedId.value)
    if (current) selectConfig(current)
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

async function removeConfig() {
  if (!selectedId.value) return
  try {
    await ElMessageBox.confirm(t('models.deleteConfirm'), t('models.delete'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await llmApi.remove(selectedId.value)
    ElMessage.success(t('models.deleted'))
    selectedId.value = ''
    startCreate()
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

onMounted(async () => {
  await loadAll()
  if (!selectedId.value) startCreate()
})
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.models')" :description="t('models.desc')">
      <template #actions>
        <el-button type="primary" @click="startCreate()">
          <el-icon class="btn-icon"><Plus /></el-icon>{{ t('models.newConfig') }}
        </el-button>
      </template>
    </PageHeader>

    <LoadingState v-if="loading" variant="skeleton" :rows="8" />

    <AppCard v-else-if="loadError" class="state-card">
      <ErrorState :message="loadError" show-retry @retry="loadAll" />
    </AppCard>

    <div v-else class="models-layout">
      <!-- 左：提供商 + 配置 -->
      <div class="models-side">
        <AppCard :title="t('models.catalog')" flush>
          <template #extra>
            <span class="catalog-hint">{{ t('models.catalogHint') }}</span>
          </template>
          <ul class="provider-list">
            <li v-for="item in catalog" :key="item.provider">
              <button
                type="button"
                class="provider"
                :class="{ 'is-active': formMode === 'create' && form.provider === item.provider }"
                :disabled="item.status === 'planned'"
                @click="startCreate(item)"
              >
                <span class="provider__name">{{ item.name }}</span>
                <el-tag
                  size="small"
                  :type="item.status === 'planned' ? 'info' : 'info'"
                  effect="plain"
                >
                  {{ item.status === 'planned' ? t('models.planned') : t('models.configurable') }}
                </el-tag>
              </button>
            </li>
          </ul>
          <p class="side-note">{{ t('models.ollamaNote') }}</p>
        </AppCard>

        <AppCard :title="t('models.myConfigs')" flush>
          <template #extra>
            <span class="count-chip">{{ configs.length }}</span>
          </template>
          <p v-if="configs.length > 0" class="config-summary">
            {{ t('models.configSummary', { verified: verifiedCount, unverified: unverifiedCount }) }}
          </p>
          <EmptyState v-if="configs.length === 0" compact :title="t('models.empty')" />
          <ul v-else class="config-list">
            <li v-for="item in configs" :key="item.config_id">
              <button
                type="button"
                class="config"
                :class="{ 'is-active': item.config_id === selectedId }"
                @click="selectConfig(item)"
              >
                <span class="config__body">
                  <span class="config__name">
                    {{ item.name }}
                    <el-tag v-if="item.is_default" size="small" type="warning" effect="plain">
                      {{ t('models.default') }}
                    </el-tag>
                  </span>
                  <span class="config__meta">{{ item.model_name || '-' }} · {{ item.key_mask || '-' }}</span>
                  <span class="config__status" :class="`is-${item.config_state}`">
                    {{ t(`models.state.${item.config_state}`) }}
                  </span>
                </span>
              </button>
            </li>
          </ul>
        </AppCard>
      </div>

      <!-- 右：配置表单 -->
      <AppCard
        class="models-main"
        :title="formMode === 'create' ? t('models.formTitleCreate') : t('models.formTitleEdit')"
      >
        <template #extra>
          <span v-if="selectedConfig?.is_default" class="default-badge">
            <el-icon><Star /></el-icon>{{ t('models.default') }}
          </span>
        </template>

        <el-form label-position="top" class="config-form">
          <div class="form-grid">
            <el-form-item :label="t('models.nameLabel')" required>
              <el-input v-model="form.name" maxlength="100" />
            </el-form-item>
            <el-form-item :label="t('models.providerLabel')">
              <el-select v-model="form.provider" @change="onProviderChange">
                <el-option
                  v-for="item in catalog.filter((entry) => entry.status === 'available')"
                  :key="item.provider"
                  :label="item.name"
                  :value="item.provider"
                />
              </el-select>
            </el-form-item>
          </div>

          <p v-if="isCustomProvider" class="custom-hint">{{ t('models.otherHint') }}</p>

          <el-form-item :label="t('models.baseUrl')" required>
            <el-input v-model="form.baseUrl" placeholder="https://api.example.com/v1" />
          </el-form-item>

          <el-form-item :label="t('models.modelName')" required>
            <el-input v-model="form.modelName" placeholder="gpt-4o-mini" />
          </el-form-item>

          <el-form-item :label="t('models.apiKey')" :required="formMode === 'create'">
            <el-input
              v-model="form.apiKey"
              type="password"
              show-password
              autocomplete="new-password"
              :placeholder="formMode === 'edit' ? t('models.apiKeyKeep') : t('models.apiKeyPlaceholder')"
            />
            <p v-if="formMode === 'edit' && selectedConfig?.key_mask" class="field-hint">
              {{ t('models.apiKey') }}：{{ selectedConfig.key_mask }}
            </p>
          </el-form-item>

          <div class="switch-row">
            <el-switch v-model="form.isEnabled" />
            <span>{{ t('models.enabled') }}</span>
            <el-switch v-model="form.isDefault" class="switch-row__second" />
            <span>{{ t('models.default') }}</span>
          </div>

          <p class="security-note">{{ t('models.securityNote') }}</p>
        </el-form>

        <!-- 测试状态 -->
        <div class="test-panel" :class="`is-${statusMeta.type}`">
          <div class="test-panel__head">
            <span class="test-panel__status">
              <el-icon v-if="statusMeta.type === 'verified'"><CircleCheck /></el-icon>
              <el-icon v-else-if="statusMeta.type === 'failed'"><CircleClose /></el-icon>
              <el-icon v-else-if="statusMeta.type === 'testing'"><Connection /></el-icon>
              <el-icon v-else><WarningFilled /></el-icon>
              {{ statusMeta.label }}
            </span>
            <span v-if="statusMeta.latency !== null" class="test-panel__latency">
              {{ t('models.latency') }}：{{ statusMeta.latency }} ms
            </span>
          </div>
          <p v-if="statusMeta.message" class="test-panel__message">{{ statusMeta.message }}</p>
          <p class="test-panel__time">
            {{ t('models.lastTested') }}：{{ statusMeta.testedAt ? formatDateTime(statusMeta.testedAt) : t('models.neverTested') }}
          </p>
        </div>

        <template #footer>
          <div class="form-actions">
            <div class="form-actions__left">
              <el-button :disabled="saving" @click="startCreate()">{{ t('models.newConfig') }}</el-button>
              <el-button
                v-if="formMode === 'edit'"
                type="danger"
                plain
                :disabled="saving"
                @click="removeConfig"
              >
                <el-icon class="btn-icon"><Delete /></el-icon>{{ t('models.delete') }}
              </el-button>
            </div>
            <div class="form-actions__right">
              <el-button
                :icon="Connection"
                :loading="testing"
                :disabled="formMode === 'create' || saving"
                @click="runTest"
              >
                {{ testing ? t('models.testing') : t('models.test') }}
              </el-button>
              <el-button
                v-if="formMode === 'edit' && !selectedConfig?.is_default"
                :icon="Star"
                :disabled="saving"
                @click="setDefault"
              >
                {{ t('models.default') }}
              </el-button>
              <el-button type="primary" :loading="saving" @click="save">
                {{ saving ? t('models.saving') : formMode === 'create' ? t('models.save') : t('models.update') }}
              </el-button>
            </div>
          </div>
        </template>
      </AppCard>
    </div>

    <!-- 任务模型：按任务覆盖模型名，留空表示跟随默认模型 -->
    <AppCard class="task-models-card" :title="t('models.taskModels.title')">
      <template #extra>
        <span class="task-models-hint">{{ t('models.taskModels.hint') }}</span>
      </template>
      <div v-loading="taskModelsLoading" class="task-models-grid">
        <div v-for="key in TASK_KEYS" :key="key" class="task-model-item">
          <label class="task-model-label">{{ t(taskLabels[key]) }}</label>
          <el-select
            v-model="taskModels[key]"
            clearable
            filterable
            allow-create
            default-first-option
            :placeholder="t('models.taskModels.placeholder')"
          >
            <el-option v-for="model in modelOptions" :key="model" :label="model" :value="model" />
          </el-select>
          <span class="task-model-effective">
            {{
              effectiveTaskModels[key]
                ? t('models.taskModels.effective', { model: effectiveTaskModels[key] })
                : t('models.taskModels.defaultModel')
            }}
          </span>
        </div>
      </div>
      <template #footer>
        <div class="form-actions">
          <span class="task-models-hint">{{ t('models.taskModels.priority') }}</span>
          <el-button type="primary" :loading="taskSaving" @click="saveTaskModels">
            {{ taskSaving ? t('models.saving') : t('models.taskModels.save') }}
          </el-button>
        </div>
      </template>
    </AppCard>

    <p class="demo-note">{{ t('models.demoNote') }}</p>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.state-card {
  min-height: 320px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.models-layout {
  display: grid;
  grid-template-columns: 330px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.task-models-card {
  margin-top: 16px;
}

.task-models-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.task-model-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.task-model-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.task-model-effective,
.task-models-hint {
  font-size: 12px;
  color: var(--rt-text-3);
}

@media (max-width: 900px) {
  .task-models-grid {
    grid-template-columns: 1fr;
  }
}

.models-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.provider-list,
.config-list {
  list-style: none;
  margin: 0;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.provider {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: 1px solid transparent;
  border-radius: var(--rt-radius-md);
  background: transparent;
  font-family: inherit;
  font-size: 13px;
  color: var(--rt-text);
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.provider:hover:not(:disabled) {
  background: var(--rt-surface-hover);
}

.provider.is-active {
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
}

.provider:disabled {
  cursor: not-allowed;
  color: var(--rt-text-3);
}

.provider__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.side-note {
  margin: 0;
  padding: 0 14px 14px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

.config {
  width: 100%;
  padding: 10px;
  border: 1px solid transparent;
  border-radius: var(--rt-radius-md);
  background: transparent;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.config:hover {
  background: var(--rt-surface-hover);
}

.config.is-active {
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
}

.config__body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.config__name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--rt-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.config__meta {
  font-size: 11px;
  color: var(--rt-text-3);
  font-family: var(--rt-font-mono);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.config__status {
  font-size: 11px;
  color: var(--rt-text-3);
}

.config__status.is-verified {
  color: var(--rt-success);
}

.config__status.is-failed {
  color: var(--rt-danger);
}

.config__status.is-unverified,
.config__status.is-incomplete {
  color: var(--rt-text-3);
}

.catalog-hint {
  font-size: 11px;
  color: var(--rt-text-3);
}

.config-summary {
  margin: 0;
  padding: 0 14px 6px;
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.custom-hint {
  margin: -4px 0 14px;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  border: 1px dashed var(--rt-border-soft);
  background: var(--rt-surface-muted);
  font-size: 12px;
  line-height: 1.65;
  color: var(--rt-text-2);
}

.count-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 7px;
  border-radius: var(--rt-radius-pill);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 11px;
}

.models-main {
  min-width: 0;
}

.default-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--rt-warning-text);
}

.config-form {
  max-width: 720px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.form-grid :deep(.el-select) {
  width: 100%;
}

.field-hint {
  margin: 6px 0 0;
  font-size: 11.5px;
  color: var(--rt-text-3);
  font-family: var(--rt-font-mono);
}

.switch-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--rt-text-2);
  margin-bottom: 12px;
}

.switch-row__second {
  margin-left: 20px;
}

.security-note {
  margin: 0 0 4px;
  padding: 10px 12px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-surface-muted);
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

.test-panel {
  margin-top: 16px;
  padding: 12px 14px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.test-panel.is-verified {
  border-color: var(--rt-success-border);
  background: var(--rt-success-soft);
}

.test-panel.is-failed {
  border-color: var(--rt-danger-border);
  background: var(--rt-danger-soft);
}

.test-panel.is-unverified,
.test-panel.is-incomplete {
  border-color: var(--rt-warning-border, var(--rt-border-soft));
  background: var(--rt-surface-muted);
}

.test-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.test-panel__status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.test-panel__latency {
  font-size: 11.5px;
  color: var(--rt-text-2);
}

.test-panel__message {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-2);
  word-break: break-word;
}

.test-panel__time {
  margin: 6px 0 0;
  font-size: 11px;
  color: var(--rt-text-3);
}

.form-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.form-actions__left,
.form-actions__right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.demo-note {
  margin: 14px 0 0;
  font-size: 11.5px;
  color: var(--rt-text-3);
}

@media (max-width: 1100px) {
  .models-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
